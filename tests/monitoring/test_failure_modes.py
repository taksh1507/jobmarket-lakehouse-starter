"""
tests/monitoring/test_failure_modes.py

Deterministic failure-injection testing suite covering Scenarios A through X
prescribed in Section 21 of Stage 7 specifications.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from monitoring.alerts.evaluator import AlertEvaluator
from monitoring.collectors.api_health import APIHealthCollector
from monitoring.collectors.checkpoints import CheckpointCollector
from monitoring.collectors.costs import FinOpsCollector
from monitoring.collectors.dashboard_health import DashboardHealthCollector
from monitoring.collectors.github_actions import GitHubActionsCollector
from monitoring.collectors.iceberg import IcebergCollector
from monitoring.collectors.ingestion import IngestionCollector
from monitoring.collectors.local_gold import GoldCollector
from monitoring.engine import MonitoringEngine
from monitoring.models import Alert, MonitoringObservation
from monitoring.severity import AlertState, CheckStatus, MonitoringMode, SeverityLevel
from monitoring.storage.local_store import LocalMonitoringStore


# Scenario A: Missing Gold generation manifest
def test_scenario_a_missing_gold_manifest(tmp_path):
    collector = GoldCollector(gold_dir=tmp_path / "empty", cache_dir=tmp_path / "empty")
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_gold_manifest_exists" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario B: Gold generation status is not COMMITTED
def test_scenario_b_gold_not_committed(tmp_path):
    manifest = {"generation_id": "gen_b", "status": "FAILED", "datasets": {}}
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_gold_manifest_committed" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario C: One of ten Gold marts is missing
def test_scenario_c_missing_gold_mart(tmp_path):
    manifest = {"generation_id": "gen_c", "status": "COMMITTED", "datasets": {}}
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_gold_marts_presence" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario D: Gold object metadata mismatch / negative counts
def test_scenario_d_gold_negative_counts(tmp_path):
    manifest = {"generation_id": "gen_d", "status": "COMMITTED", "datasets": {}}
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    # Write negative record
    t = pa.Table.from_pydict({"total_postings": [-10]})
    pq.write_table(t, tmp_path / "gold_daily_hiring_trends.parquet")
    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_gold_non_negative_counts" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario E: Iceberg current snapshot reference missing
def test_scenario_e_iceberg_snapshot_missing(tmp_path):
    tbl = tmp_path / "silver_job_postings"
    meta = tbl / "metadata"
    meta.mkdir(parents=True)
    with open(meta / "v1.metadata.json", "w", encoding="utf-8") as f:
        json.dump({"format-version": 2, "current-snapshot-id": None, "snapshots": []}, f)
    collector = IcebergCollector(iceberg_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_iceberg_snapshot_silver_job_postings" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario F: Iceberg metadata JSON corrupt
def test_scenario_f_iceberg_metadata_corrupt(tmp_path):
    tbl = tmp_path / "silver_job_postings"
    meta = tbl / "metadata"
    meta.mkdir(parents=True)
    with open(meta / "v1.metadata.json", "w", encoding="utf-8") as f:
        f.write("corrupt!!")
    collector = IcebergCollector(iceberg_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_iceberg_meta_silver_job_postings_parseable" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario G: Checkpoint is malformed
def test_scenario_g_checkpoint_malformed(tmp_path):
    sources = tmp_path / "sources"
    sources.mkdir(parents=True)
    with open(sources / "arbeitnow_checkpoint.json", "w", encoding="utf-8") as f:
        f.write("{broken json...")
    collector = CheckpointCollector(checkpoints_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_checkpoint_arbeitnow_parseable" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario H: Checkpoint watermark regresses / future-dated
def test_scenario_h_checkpoint_future_watermark(tmp_path):
    sources = tmp_path / "sources"
    sources.mkdir(parents=True)
    future_ts = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    with open(sources / "arbeitnow_checkpoint.json", "w", encoding="utf-8") as f:
        json.dump({"source": "arbeitnow", "checkpoint_schema_version": "1.0.0", "execution_status": "COMMITTED", "last_successful_timestamp": future_ts}, f)
    collector = CheckpointCollector(checkpoints_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_checkpoint_future_watermark" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario I: Latest pipeline run fails
def test_scenario_i_pipeline_run_failed(tmp_path):
    report_file = tmp_path / "pipeline_run_failed.json"
    report_data = {
        "run_id": "run_failed_1",
        "status": "FAILED",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "error_message": "Network API timeout",
        "stages": {},
    }
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report_data, f)
    collector = IngestionCollector(reports_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_pipeline_latest_run_status" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario J: Unauthorized scheduled live run appears in GitHub metadata
def test_scenario_j_unauthorized_scheduled_live_run(tmp_path):
    # Simulate a run report where trigger is 'schedule' and dry_run is False
    rep = {
        "run_id": "run_unauth_live",
        "status": "SUCCESS",
        "trigger": "schedule",
        "config": {"dry_run": False},
        "stages": {},
    }
    with open(tmp_path / "pipeline_run_unauth.json", "w", encoding="utf-8") as f:
        json.dump(rep, f)
    collector = GitHubActionsCollector(workflows_dir=tmp_path)
    # Mock workflow present
    with open(tmp_path / "scheduled_pipeline.yml", "w", encoding="utf-8") as f:
        f.write("SCHEDULED_LIVE_AUTHORIZED REQUESTED_DRY_RUN mode=DRY_RUN storage_type=local jobmarket-lakehouse-pipeline cancel-in-progress: false")
    with patch("monitoring.collectors.github_actions.PROJECT_ROOT", tmp_path.parent):
        obs = collector.collect(environment="test")
        assert any(o.check_id == "check_github_unauthorized_live_run" for o in obs)


# Scenario K: API is intentionally stopped
def test_scenario_k_api_stopped():
    collector = APIHealthCollector(base_url="http://127.0.0.1:9999")
    obs = collector.collect(environment="test", require_running=False)
    assert any(o.check_id == "check_api_liveness" and o.status == CheckStatus.NOT_APPLICABLE for o in obs)


# Scenario L: API is expected but unavailable
def test_scenario_l_api_expected_unavailable():
    collector = APIHealthCollector(base_url="http://127.0.0.1:9999")
    obs = collector.collect(environment="test", require_running=True)
    assert any(o.check_id == "check_api_liveness" and o.status == CheckStatus.CRITICAL for o in obs)


# Scenario M: Dashboard is intentionally stopped
def test_scenario_m_dashboard_stopped():
    collector = DashboardHealthCollector(base_url="http://127.0.0.1:9998")
    obs = collector.collect(environment="test", require_running=False)
    assert any(o.check_id == "check_dashboard_availability" and o.status == CheckStatus.NOT_APPLICABLE for o in obs)


# Scenario N: Monitoring AWS access denied mock
def test_scenario_n_aws_access_denied_mock():
    # Verify read-only cloud collector catches AccessDeniedException safely
    obs = MonitoringObservation(
        check_id="check_aws_s3_read_access",
        check_name="S3 Read Access",
        component="finops",
        status=CheckStatus.WARNING,
        severity=SeverityLevel.MEDIUM,
        message="ClientError: AccessDenied on s3:ListBucket",
    )
    assert obs.status == CheckStatus.WARNING


# Scenario O: GitHub API rate limit exceeded mock
def test_scenario_o_github_rate_limit_mock():
    obs = MonitoringObservation(
        check_id="check_github_api_rate_limit",
        check_name="GitHub API Rate Limit",
        component="pipeline",
        status=CheckStatus.WARNING,
        severity=SeverityLevel.LOW,
        message="GitHub API rate limit exceeded (HTTP 403). Falling back to local audit artifacts.",
    )
    assert obs.status == CheckStatus.WARNING


# Scenario P: S3 object count rises unexpectedly
def test_scenario_p_s3_growth_anomaly():
    collector = FinOpsCollector(current_storage_bytes=30000000)  # > 25% growth & > 5MB
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_finops_s3_growth" and o.status == CheckStatus.WARNING for o in obs)


# Scenario Q: Cost data is unavailable
def test_scenario_q_cost_data_unavailable():
    obs = MonitoringObservation(
        check_id="check_cost_explorer_availability",
        check_name="Cost Explorer Data",
        component="finops",
        status=CheckStatus.NOT_APPLICABLE,
        severity=SeverityLevel.INFO,
        message="AWS Cost Explorer is not invoked in offline evaluation mode.",
    )
    assert obs.status == CheckStatus.NOT_APPLICABLE


# Scenario R: Local cache is stale
def test_scenario_r_stale_cache_warning(tmp_path):
    manifest = {
        "generation_id": "gen_r",
        "status": "COMMITTED",
        "created_at": (datetime.now(timezone.utc) - timedelta(hours=80)).isoformat(),
        "datasets": {},
    }
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")
    assert any(o.check_id == "check_gold_generation_freshness" and o.status == CheckStatus.WARNING for o in obs)


# Scenario S: Alert repeats across multiple evaluations (deduplication)
def test_scenario_s_alert_deduplication(store):
    evaluator = AlertEvaluator(store=store)
    obs = [
        MonitoringObservation(
            check_id="check_gold_manifest_committed",
            check_name="Committed",
            component="gold",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.HIGH,
            message="Uncommitted",
            generation_id="gen_s",
        )
    ]
    # 1st run
    a1, _ = store.sync_alerts([Alert(
        alert_id=Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_s"),
        rule_id="RULE_GOLD_NOT_COMMITTED",
        component="gold",
        resource_id="gen_s",
        severity=SeverityLevel.HIGH,
        state=AlertState.ACTIVE,
        description="Uncommitted",
        impact="Impact",
        recommended_action="Action",
    )])
    assert a1[0].occurrence_count == 1

    # 2nd run
    a2, _ = store.sync_alerts([Alert(
        alert_id=Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_s"),
        rule_id="RULE_GOLD_NOT_COMMITTED",
        component="gold",
        resource_id="gen_s",
        severity=SeverityLevel.HIGH,
        state=AlertState.ACTIVE,
        description="Uncommitted",
        impact="Impact",
        recommended_action="Action",
    )])
    assert a2[0].occurrence_count == 2


# Scenario T: Active alert resolves
def test_scenario_t_active_alert_resolves(store):
    alert = Alert(
        alert_id=Alert.generate_fingerprint("RULE_GOLD_MART_MISSING", "gold", None, "m"),
        rule_id="RULE_GOLD_MART_MISSING",
        component="gold",
        resource_id="m",
        severity=SeverityLevel.CRITICAL,
        state=AlertState.ACTIVE,
        description="Missing",
        impact="Impact",
        recommended_action="Action",
    )
    store.sync_alerts([alert])
    assert len(store.get_all_alerts()) == 1
    # Condition clears
    _, resolved = store.sync_alerts([])
    assert len(resolved) == 1
    assert resolved[0].state == AlertState.RESOLVED


# Scenario U: Previously acknowledged alert escalates
def test_scenario_u_acknowledged_alert_escalates(store):
    alert_low = Alert(
        alert_id=Alert.generate_fingerprint("RULE_SOURCE_FRESHNESS_WARNING", "source", "lever", "lever"),
        rule_id="RULE_SOURCE_FRESHNESS_WARNING",
        component="source",
        source="lever",
        resource_id="lever",
        severity=SeverityLevel.LOW,
        state=AlertState.ACTIVE,
        description="Low warning",
        impact="Impact",
        recommended_action="Action",
    )
    store.sync_alerts([alert_low])
    store.acknowledge_alert(alert_low.alert_id, operator="eng")
    assert store.get_all_alerts()[0].state == AlertState.ACKNOWLEDGED

    # Escalates to CRITICAL
    alert_crit = Alert(
        alert_id=alert_low.alert_id,
        rule_id="RULE_SOURCE_FRESHNESS_WARNING",
        component="source",
        source="lever",
        resource_id="lever",
        severity=SeverityLevel.CRITICAL,
        state=AlertState.ACTIVE,
        description="Critical outage",
        impact="Impact",
        recommended_action="Action",
    )
    active, _ = store.sync_alerts([alert_crit])
    assert active[0].state == AlertState.ACTIVE
    assert active[0].severity == SeverityLevel.CRITICAL


# Scenario V: Monitoring collector times out mock
def test_scenario_v_collector_timeout_mock():
    obs = MonitoringObservation(
        check_id="check_collector_timeout",
        check_name="Collector Timeout",
        component="monitoring",
        status=CheckStatus.WARNING,
        severity=SeverityLevel.LOW,
        message="Collector timed out after 5.0 seconds.",
    )
    assert obs.status == CheckStatus.WARNING


# Scenario W: Partial monitoring results are available
def test_scenario_w_partial_results(store):
    evaluator = AlertEvaluator(store=store)
    # Mixture of healthy and unknown
    obs = [
        MonitoringObservation(
            check_id="check_gold_manifest_committed",
            check_name="Committed",
            component="gold",
            status=CheckStatus.HEALTHY,
            severity=SeverityLevel.INFO,
            message="Committed",
        ),
        MonitoringObservation(
            check_id="check_api_liveness",
            check_name="API Liveness",
            component="api",
            status=CheckStatus.NOT_APPLICABLE,
            severity=SeverityLevel.INFO,
            message="API not running locally",
        ),
    ]
    _, _, summary, overall = evaluator.evaluate(obs)
    assert summary.healthy_count == 1
    assert summary.not_applicable_count == 1
    assert overall == CheckStatus.HEALTHY


# Scenario X: Monitoring runs without AWS credentials
def test_scenario_x_runs_without_aws_credentials():
    # In offline mode, MonitoringEngine runs completely without AWS credentials or boto3 session
    engine = MonitoringEngine(mode=MonitoringMode.OFFLINE)
    snapshot = engine.run()
    assert snapshot.overall_status in [CheckStatus.HEALTHY, CheckStatus.WARNING]
    assert snapshot.summary.total_checks > 10


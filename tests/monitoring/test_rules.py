"""
tests/monitoring/test_rules.py

Unit tests for deterministic alert rule triggers and candidate alert generation.
"""
from monitoring.models import MonitoringObservation
from monitoring.rules import (
    ALL_ALERT_RULES,
    _eval_gold_manifest_missing,
    _eval_gold_marts_missing,
    _eval_gold_not_committed,
    _eval_iceberg_snapshot_missing,
    _eval_pipeline_run_failed,
    _eval_unauthorized_scheduled_run,
    evaluate_all_rules,
)
from monitoring.severity import AlertState, CheckStatus, SeverityLevel


def test_rule_count_meets_minimum():
    """Verify at least 20 alert rules are registered."""
    assert len(ALL_ALERT_RULES) >= 20


def test_rule_gold_manifest_missing_triggers():
    """Verify RULE_GOLD_MANIFEST_MISSING fires when check status is CRITICAL."""
    obs = [
        MonitoringObservation(
            check_id="check_gold_manifest_exists",
            check_name="Gold Generation Manifest Exists",
            component="gold",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.CRITICAL,
            message="Manifest missing",
        )
    ]
    alerts = _eval_gold_manifest_missing(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_GOLD_MANIFEST_MISSING"
    assert alerts[0].severity == SeverityLevel.CRITICAL
    assert alerts[0].state == AlertState.ACTIVE


def test_rule_gold_not_committed_triggers():
    """Verify RULE_GOLD_NOT_COMMITTED fires when status is not COMMITTED."""
    obs = [
        MonitoringObservation(
            check_id="check_gold_manifest_committed",
            check_name="Gold Generation Committed Status",
            component="gold",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.HIGH,
            message="Status is IN_PROGRESS",
            generation_id="gen_fail_001",
        )
    ]
    alerts = _eval_gold_not_committed(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_GOLD_NOT_COMMITTED"
    assert alerts[0].resource_id == "gen_fail_001"


def test_rule_gold_marts_missing_triggers():
    """Verify RULE_GOLD_MART_MISSING fires when marts are missing."""
    obs = [
        MonitoringObservation(
            check_id="check_gold_marts_presence",
            check_name="All 10 Gold Marts Present & Valid",
            component="gold",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.CRITICAL,
            message="Missing marts",
            evidence={"missing": ["gold_skill_demand"]},
        )
    ]
    alerts = _eval_gold_marts_missing(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_GOLD_MART_MISSING"


def test_rule_iceberg_snapshot_missing_triggers():
    """Verify RULE_ICEBERG_SNAPSHOT_MISSING fires when current snapshot is missing."""
    obs = [
        MonitoringObservation(
            check_id="check_iceberg_snapshot_silver_job_postings",
            check_name="Iceberg Current Snapshot",
            component="iceberg",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.HIGH,
            message="No snapshot",
            evidence={"table": "silver_job_postings"},
        )
    ]
    alerts = _eval_iceberg_snapshot_missing(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_ICEBERG_SNAPSHOT_MISSING"
    assert alerts[0].resource_id == "silver_job_postings"


def test_rule_pipeline_run_failed_triggers():
    """Verify RULE_PIPELINE_RUN_FAILED fires when latest run status is CRITICAL."""
    obs = [
        MonitoringObservation(
            check_id="check_pipeline_latest_run_status",
            check_name="Latest Pipeline Execution Status",
            component="pipeline",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.CRITICAL,
            message="Stage failed: silver_transformation",
            run_id="run_failed_999",
            evidence={"error": "Schema mismatch"},
        )
    ]
    alerts = _eval_pipeline_run_failed(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_PIPELINE_RUN_FAILED"
    assert alerts[0].resource_id == "run_failed_999"


def test_rule_unauthorized_scheduled_run_triggers():
    """Verify RULE_UNAUTHORIZED_SCHEDULED_RUN fires when live scheduled run is detected."""
    obs = [
        MonitoringObservation(
            check_id="check_github_unauthorized_live_run",
            check_name="Unauthorized Live Scheduled Run Detection",
            component="pipeline",
            status=CheckStatus.CRITICAL,
            severity=SeverityLevel.CRITICAL,
            message="Unauthorized live scheduled pipeline run detected: run_unauthorized_123",
            evidence={"run_id": "run_unauthorized_123"},
        )
    ]
    alerts = _eval_unauthorized_scheduled_run(obs)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "RULE_UNAUTHORIZED_SCHEDULED_RUN"
    assert alerts[0].severity == SeverityLevel.CRITICAL


def test_evaluate_all_rules_healthy():
    """Verify evaluate_all_rules produces zero alerts when all observations are healthy."""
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
            check_id="check_finops_zero_paid_athena",
            check_name="Athena Zero",
            component="finops",
            status=CheckStatus.HEALTHY,
            severity=SeverityLevel.INFO,
            message="Zero paid queries",
        ),
    ]
    alerts = evaluate_all_rules(obs)
    assert len(alerts) == 0


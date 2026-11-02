"""
tests/monitoring/test_collectors.py

Unit tests for monitoring collectors in local and offline execution profiles.
"""
from monitoring.collector_registry import CollectorRegistry
from monitoring.collectors.checkpoints import CheckpointCollector
from monitoring.collectors.costs import FinOpsCollector
from monitoring.collectors.github_actions import GitHubActionsCollector
from monitoring.collectors.iceberg import IcebergCollector
from monitoring.collectors.ingestion import IngestionCollector
from monitoring.collectors.local_gold import GoldCollector
from monitoring.collectors.sources import SourcesCollector
from monitoring.severity import CheckStatus, MonitoringMode


def test_gold_collector_offline():
    """Verify GoldCollector produces observations on existing local data."""
    collector = GoldCollector()
    obs = collector.collect(environment="test")
    assert len(obs) > 0

    check_ids = [o.check_id for o in obs]
    assert "check_gold_manifest_committed" in check_ids
    assert "check_gold_marts_presence" in check_ids


def test_ingestion_collector_finds_reports():
    """Verify IngestionCollector scans and parses local pipeline execution reports."""
    collector = IngestionCollector()
    obs = collector.collect(environment="test")
    assert len(obs) > 0

    check_ids = [o.check_id for o in obs]
    assert "check_pipeline_latest_run_status" in check_ids


def test_checkpoint_collector_arbeitnow():
    """Verify CheckpointCollector parses local Arbeitnow checkpoint."""
    collector = CheckpointCollector()
    obs = collector.collect(environment="test")
    assert len(obs) > 0

    check_ids = [o.check_id for o in obs]
    assert "check_checkpoint_schema_version" in check_ids
    assert "check_checkpoint_committed_status" in check_ids


def test_iceberg_collector_all_four_tables():
    """Verify IcebergCollector validates all 4 Silver tables."""
    collector = IcebergCollector()
    obs = collector.collect(environment="test")
    assert len(obs) >= 4

    # Check for all four tables
    tables = ["silver_job_postings", "silver_job_skills", "silver_ingestion_runs", "silver_data_quality"]
    for t in tables:
        assert any(o.evidence.get("table") == t for o in obs if o.check_id.startswith("check_iceberg_snapshot_"))


def test_github_actions_collector_fail_closed_guard():
    """Verify GitHubActionsCollector validates fail-closed dual authorization."""
    collector = GitHubActionsCollector()
    obs = collector.collect(environment="test")
    assert len(obs) > 0

    guard_obs = next((o for o in obs if o.check_id == "check_github_fail_closed_guard"), None)
    assert guard_obs is not None
    assert guard_obs.status == CheckStatus.HEALTHY


def test_sources_collector_eight_providers():
    """Verify SourcesCollector evaluates all 8 operational providers without false errors."""
    collector = SourcesCollector()
    obs = collector.collect(environment="test")
    assert len(obs) == 8

    # Ensure none are marked CRITICAL simply due to inactivity
    assert all(o.status != CheckStatus.CRITICAL for o in obs)


def test_finops_collector_zero_paid_athena():
    """Verify FinOpsCollector enforces zero paid Athena queries."""
    collector = FinOpsCollector(paid_athena_queries=0)
    obs = collector.collect(environment="test")
    athena_obs = next((o for o in obs if o.check_id == "check_finops_zero_paid_athena"), None)
    assert athena_obs is not None
    assert athena_obs.status == CheckStatus.HEALTHY


def test_collector_registry_offline_mode():
    """Verify CollectorRegistry executes all offline collectors."""
    registry = CollectorRegistry(mode=MonitoringMode.OFFLINE)
    obs = registry.collect_all()
    assert len(obs) > 15
    components = set(o.component for o in obs)
    assert "gold" in components
    assert "pipeline" in components
    assert "iceberg" in components
    assert "checkpoint" in components
    assert "finops" in components


def test_collector_registry_demo_mode():
    """Verify CollectorRegistry returns labeled demo observations in demo mode."""
    registry = CollectorRegistry(mode=MonitoringMode.DEMO)
    obs = registry.collect_all()
    assert len(obs) > 0
    assert all("[DEMO]" in o.message for o in obs)


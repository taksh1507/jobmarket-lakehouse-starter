"""
tests/monitoring/test_costs.py

Unit tests for FinOps cost guardrails, storage growth anomaly detection, and Athena limits.
"""
from monitoring.collectors.costs import FinOpsCollector
from monitoring.config import BASELINE_S3_STORAGE_BYTES
from monitoring.severity import CheckStatus


def test_finops_zero_paid_athena_enforcement():
    """Verify zero paid Athena queries passes FinOps check."""
    collector = FinOpsCollector(paid_athena_queries=0)
    obs = collector.collect(environment="test")
    athena_obs = next((o for o in obs if o.check_id == "check_finops_zero_paid_athena"), None)
    assert athena_obs.status == CheckStatus.HEALTHY


def test_finops_paid_athena_query_breach():
    """Verify non-zero paid Athena query triggers CRITICAL FinOps alert."""
    collector = FinOpsCollector(paid_athena_queries=3)
    obs = collector.collect(environment="test")
    athena_obs = next((o for o in obs if o.check_id == "check_finops_zero_paid_athena"), None)
    assert athena_obs.status == CheckStatus.CRITICAL


def test_finops_s3_growth_anomaly_detected():
    """Verify storage growth exceeding threshold triggers WARNING."""
    # Double the baseline bytes
    massive_storage = BASELINE_S3_STORAGE_BYTES * 2
    collector = FinOpsCollector(current_storage_bytes=massive_storage)
    obs = collector.collect(environment="test")

    growth_obs = next((o for o in obs if o.check_id == "check_finops_s3_growth"), None)
    assert growth_obs is not None
    assert growth_obs.status == CheckStatus.WARNING


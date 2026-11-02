"""
tests/monitoring/test_api_health.py

Unit tests for API and Dashboard health collectors with latency thresholds and offline handling.
"""
from monitoring.collectors.api_health import APIHealthCollector
from monitoring.collectors.dashboard_health import DashboardHealthCollector
from monitoring.severity import CheckStatus


def test_api_collector_offline_not_applicable():
    """Verify API collector does not raise or fail critically when API is not running in offline profile."""
    collector = APIHealthCollector(base_url="http://127.0.0.1:9999")  # Unreachable port
    obs = collector.collect(environment="test", require_running=False)

    assert len(obs) == 1
    assert obs[0].check_id == "check_api_liveness"
    assert obs[0].status == CheckStatus.NOT_APPLICABLE


def test_api_collector_fails_when_require_running():
    """Verify API collector flags CRITICAL when require_running=True and process is down."""
    collector = APIHealthCollector(base_url="http://127.0.0.1:9999")  # Unreachable port
    obs = collector.collect(environment="test", require_running=True)

    assert len(obs) == 1
    assert obs[0].status == CheckStatus.CRITICAL


def test_dashboard_collector_offline_not_applicable():
    """Verify dashboard collector reports NOT_APPLICABLE when not running in offline profile."""
    collector = DashboardHealthCollector(base_url="http://127.0.0.1:9998")  # Unreachable port
    obs = collector.collect(environment="test", require_running=False)

    assert len(obs) == 1
    assert obs[0].check_id == "check_dashboard_availability"
    assert obs[0].status == CheckStatus.NOT_APPLICABLE


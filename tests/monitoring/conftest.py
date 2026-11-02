"""
tests/monitoring/conftest.py

Fixtures and test helpers for monitoring and alerting test suites.
"""
import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SRC_DIR = ROOT_DIR / "src"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel
from monitoring.storage.local_store import LocalMonitoringStore


@pytest.fixture
def temp_db_path(tmp_path) -> Path:
    """Isolated temporary SQLite database file for testing."""
    return tmp_path / "test_monitoring.db"


@pytest.fixture
def store(temp_db_path) -> LocalMonitoringStore:
    """Instantiate a clean LocalMonitoringStore in a temporary directory."""
    return LocalMonitoringStore(db_path=temp_db_path)


@pytest.fixture
def sample_healthy_observation() -> MonitoringObservation:
    """Sample healthy observation fixture."""
    return MonitoringObservation(
        check_id="check_gold_manifest_committed",
        check_name="Gold Generation Committed Status",
        component="gold",
        status=CheckStatus.HEALTHY,
        severity=SeverityLevel.INFO,
        message="Gold generation committed.",
        evidence={"status": "COMMITTED"},
    )

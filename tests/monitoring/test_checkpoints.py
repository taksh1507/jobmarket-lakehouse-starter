"""
tests/monitoring/test_checkpoints.py

Unit tests for checkpoint collector schema validation, watermark checks, and error handling.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from monitoring.collectors.checkpoints import CheckpointCollector
from monitoring.severity import CheckStatus


def test_checkpoint_schema_version_mismatch(tmp_path):
    """Verify incompatible schema version triggers CRITICAL status."""
    cp_dir = tmp_path / "sources"
    cp_dir.mkdir(parents=True)
    cp_file = cp_dir / "arbeitnow_checkpoint.json"

    data = {
        "source": "arbeitnow",
        "last_successful_run_id": "run_test_001",
        "checkpoint_schema_version": "2.0.0",  # Incompatible
        "execution_status": "COMMITTED",
    }
    with open(cp_file, "w", encoding="utf-8") as f:
        json.dump(data, f)

    collector = CheckpointCollector(checkpoints_dir=tmp_path)
    obs = collector.collect(environment="test")

    ver_obs = next((o for o in obs if o.check_id == "check_checkpoint_schema_version"), None)
    assert ver_obs is not None
    assert ver_obs.status == CheckStatus.CRITICAL


def test_checkpoint_future_watermark_flagged(tmp_path):
    """Verify future-dated checkpoint watermark is flagged as CRITICAL."""
    cp_dir = tmp_path / "sources"
    cp_dir.mkdir(parents=True)
    cp_file = cp_dir / "arbeitnow_checkpoint.json"

    future_ts = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    data = {
        "source": "arbeitnow",
        "last_successful_run_id": "run_test_002",
        "checkpoint_schema_version": "1.0.0",
        "execution_status": "COMMITTED",
        "last_successful_timestamp": future_ts,
    }
    with open(cp_file, "w", encoding="utf-8") as f:
        json.dump(data, f)

    collector = CheckpointCollector(checkpoints_dir=tmp_path)
    obs = collector.collect(environment="test")

    fut_obs = next((o for o in obs if o.check_id == "check_checkpoint_future_watermark"), None)
    assert fut_obs is not None
    assert fut_obs.status == CheckStatus.CRITICAL


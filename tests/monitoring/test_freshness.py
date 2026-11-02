"""
tests/monitoring/test_freshness.py

Unit tests for schedule-aware data freshness monitoring and threshold evaluation.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json

from monitoring.collectors.local_gold import GoldCollector
from monitoring.severity import CheckStatus, SeverityLevel


def test_gold_freshness_within_healthy_threshold(tmp_path):
    """Verify Gold generation under warning threshold is marked HEALTHY."""
    manifest_data = {
        "generation_id": "gen_fresh_100",
        "created_at": (datetime.now(timezone.utc) - timedelta(hours=10)).isoformat(),
        "status": "COMMITTED",
        "datasets": {},
    }
    manifest_file = tmp_path / "latest_generation.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f)

    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")

    fresh_obs = next((o for o in obs if o.check_id == "check_gold_generation_freshness"), None)
    assert fresh_obs is not None
    assert fresh_obs.status == CheckStatus.HEALTHY


def test_gold_freshness_aging_with_schedule_disarmed(tmp_path):
    """
    Verify aging Gold generation (>96h) produces WARNING, not CRITICAL,
    because scheduled live ingestion is intentionally disarmed.
    """
    manifest_data = {
        "generation_id": "gen_old_100",
        "created_at": (datetime.now(timezone.utc) - timedelta(hours=120)).isoformat(),
        "status": "COMMITTED",
        "datasets": {},
    }
    manifest_file = tmp_path / "latest_generation.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f)

    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")

    fresh_obs = next((o for o in obs if o.check_id == "check_gold_generation_freshness"), None)
    assert fresh_obs is not None
    # Crucial requirement: Must NOT be CRITICAL when pipeline is deliberately disarmed!
    assert fresh_obs.status == CheckStatus.WARNING
    assert fresh_obs.severity == SeverityLevel.LOW
    assert "disarmed" in fresh_obs.message.lower()


def test_gold_freshness_unparseable_timestamp(tmp_path):
    """Verify invalid timestamp returns UNKNOWN without raising unhandled exception."""
    manifest_data = {
        "generation_id": "gen_bad_ts",
        "created_at": "invalid-timestamp-format",
        "status": "COMMITTED",
        "datasets": {},
    }
    manifest_file = tmp_path / "latest_generation.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f)

    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")

    fresh_obs = next((o for o in obs if o.check_id == "check_gold_generation_freshness"), None)
    assert fresh_obs is not None
    assert fresh_obs.status == CheckStatus.UNKNOWN


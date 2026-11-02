"""
tests/monitoring/test_iceberg.py

Unit tests for Iceberg metadata inspection, snapshot tracking, and corrupt metadata handling.
"""
import json
from pathlib import Path

from monitoring.collectors.iceberg import IcebergCollector
from monitoring.severity import CheckStatus


def test_iceberg_missing_snapshot_reference(tmp_path):
    """Verify orphaned current-snapshot-id is detected as CRITICAL."""
    tbl_dir = tmp_path / "silver_job_postings"
    meta_dir = tbl_dir / "metadata"
    meta_dir.mkdir(parents=True)

    meta_content = {
        "format-version": 2,
        "current-snapshot-id": 999999999,
        "snapshots": [
            {"snapshot-id": 111111111, "timestamp-ms": 1000}
        ],
    }
    with open(meta_dir / "v1.metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta_content, f)

    collector = IcebergCollector(iceberg_dir=tmp_path)
    obs = collector.collect(environment="test")

    snap_obs = next((o for o in obs if o.check_id == "check_iceberg_snapshot_silver_job_postings"), None)
    assert snap_obs is not None
    assert snap_obs.status == CheckStatus.CRITICAL


def test_iceberg_corrupt_metadata_json(tmp_path):
    """Verify unparseable Iceberg metadata JSON is detected as CRITICAL."""
    tbl_dir = tmp_path / "silver_job_postings"
    meta_dir = tbl_dir / "metadata"
    meta_dir.mkdir(parents=True)

    with open(meta_dir / "v1.metadata.json", "w", encoding="utf-8") as f:
        f.write("{corrupt json...")

    collector = IcebergCollector(iceberg_dir=tmp_path)
    obs = collector.collect(environment="test")

    parse_obs = next((o for o in obs if o.check_id == "check_iceberg_meta_silver_job_postings_parseable"), None)
    assert parse_obs is not None
    assert parse_obs.status == CheckStatus.CRITICAL


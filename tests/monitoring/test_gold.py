"""
tests/monitoring/test_gold.py

Unit tests for Gold generation manifest inspection and non-negative record invariants.
"""
import json
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq

from monitoring.collectors.local_gold import GoldCollector
from monitoring.severity import CheckStatus


def test_gold_uncommitted_status_flagged(tmp_path):
    """Verify non-COMMITTED Gold status produces CRITICAL check."""
    manifest = {
        "generation_id": "gen_in_progress",
        "status": "IN_PROGRESS",
        "datasets": {},
    }
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)

    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")

    comm_obs = next((o for o in obs if o.check_id == "check_gold_manifest_committed"), None)
    assert comm_obs is not None
    assert comm_obs.status == CheckStatus.CRITICAL


def test_gold_negative_records_flagged(tmp_path):
    """Verify negative metric counts in Gold Parquet files are flagged."""
    manifest = {
        "generation_id": "gen_negative_test",
        "status": "COMMITTED",
        "datasets": {"gold_daily_hiring_trends": {}},
    }
    with open(tmp_path / "latest_generation.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f)

    # Write a table with a negative total_postings value
    data = {
        "posting_date": ["2026-11-01"],
        "total_postings": [-5],  # Invalid negative count!
    }
    table = pa.Table.from_pydict(data)
    pq.write_table(table, tmp_path / "gold_daily_hiring_trends.parquet")

    collector = GoldCollector(gold_dir=tmp_path, cache_dir=tmp_path)
    obs = collector.collect(environment="test")

    neg_obs = next((o for o in obs if o.check_id == "check_gold_non_negative_counts"), None)
    assert neg_obs is not None
    assert neg_obs.status == CheckStatus.CRITICAL


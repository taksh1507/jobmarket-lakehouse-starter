"""
tests/dashboard/test_dashboard_loader.py

Unit tests for dashboard data loader, cache management, fallback behavior,
corrupted file handling, and demo mode.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import pytest
import pandas as pd

from dashboard.config import EXPECTED_GOLD_DATASETS
from dashboard.data.loader import (
    DataBundle,
    load_dashboard_data,
    load_from_parquet_dir,
    parse_iso_timestamp,
)


def test_parse_iso_timestamp_valid():
    ts = parse_iso_timestamp("2026-11-02T12:00:00Z")
    assert ts is not None
    assert ts.year == 2026
    assert ts.tzinfo is not None

    ts2 = parse_iso_timestamp("2026-11-02T12:00:00+00:00")
    assert ts2 is not None
    assert ts2.year == 2026


def test_parse_iso_timestamp_invalid():
    assert parse_iso_timestamp(None) is None
    assert parse_iso_timestamp("") is None
    assert parse_iso_timestamp("invalid-date") is None


def test_load_demo_mode():
    bundle = load_dashboard_data(mode="demo")
    assert isinstance(bundle, DataBundle)
    assert bundle.cache_mode == "demo"
    assert bundle.generation_id.startswith("gold_gen_demo")
    assert bundle.validation_report.is_valid is True

    # Verify all 10 expected datasets are present and non-empty
    for ds_name in EXPECTED_GOLD_DATASETS:
        df = bundle.get(ds_name)
        assert isinstance(df, pd.DataFrame)
        assert not df.empty, f"Demo dataset {ds_name} should not be empty"


def test_databundle_get_missing():
    bundle = load_dashboard_data(mode="demo")
    missing_df = bundle.get("non_existent_mart")
    assert isinstance(missing_df, pd.DataFrame)
    assert missing_df.empty


def test_load_from_empty_directory(tmp_path: Path):
    empty_dir = tmp_path / "empty_gold"
    empty_dir.mkdir()

    datasets, manifest = load_from_parquet_dir(empty_dir)
    assert isinstance(datasets, dict)
    assert manifest == {}
    for ds_name in EXPECTED_GOLD_DATASETS:
        assert ds_name in datasets
        assert datasets[ds_name].empty


def test_load_from_corrupted_parquet(tmp_path: Path):
    corrupt_dir = tmp_path / "corrupt_gold"
    corrupt_dir.mkdir()

    # Write corrupt binary bytes to a parquet file
    corrupt_file = corrupt_dir / "gold_daily_hiring_trends.parquet"
    corrupt_file.write_bytes(b"CORRUPTED_PARQUET_HEADER_INVALID_DATA")

    datasets, manifest = load_from_parquet_dir(corrupt_dir)
    assert "gold_daily_hiring_trends" in datasets
    assert datasets["gold_daily_hiring_trends"].empty


def test_load_from_parquet_nested_structure(tmp_path: Path):
    nested_dir = tmp_path / "nested_gold"
    nested_dir.mkdir()

    # Create subfolder gold_skill_demand/gold_skill_demand.parquet
    sub = nested_dir / "gold_skill_demand"
    sub.mkdir()
    sample_df = pd.DataFrame([{"skill_name": "Python", "demand_count": 42}])
    sample_df.to_parquet(sub / "gold_skill_demand.parquet")

    # Create manifest
    manifest_data = {"generation_id": "gen_test_nested", "created_at": "2026-11-02T12:00:00Z"}
    (nested_dir / "generation_manifest.json").write_text(json.dumps(manifest_data), encoding="utf-8")

    datasets, manifest = load_from_parquet_dir(nested_dir)
    assert not datasets["gold_skill_demand"].empty
    assert datasets["gold_skill_demand"]["skill_name"].iloc[0] == "Python"
    assert manifest["generation_id"] == "gen_test_nested"

"""
tests/dashboard/test_dashboard_exports.py

Unit tests for data export layer: CSV byte generation, JSON formatting,
and standardized artifact naming.
"""
from datetime import datetime, timezone
import json
import pandas as pd
import pytest

from dashboard.data.exports import (
    dataframe_to_csv_bytes,
    generate_export_filename,
    metadata_to_json_str,
)


def test_dataframe_to_csv_bytes_empty():
    assert dataframe_to_csv_bytes(pd.DataFrame()) == b""


def test_dataframe_to_csv_bytes_valid():
    df = pd.DataFrame([{"col_a": "val1", "col_b": 100}])
    b = dataframe_to_csv_bytes(df)
    assert isinstance(b, bytes)
    assert b"col_a,col_b" in b
    assert b"val1,100" in b


def test_metadata_to_json_str():
    data = {
        "generation_id": "gen_123",
        "created_at": datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc),
        "total_records": 484,
    }
    json_str = metadata_to_json_str(data)
    parsed = json.loads(json_str)
    assert parsed["generation_id"] == "gen_123"
    assert "2026-11-02" in parsed["created_at"]
    assert parsed["total_records"] == 484


def test_generate_export_filename():
    fname = generate_export_filename("gold_daily_hiring_trends", "gold_gen_1793623841_682652", "csv")
    assert fname.startswith("jobmarket_gold_daily_hiring_trends_1793623841_")
    assert fname.endswith(".csv")

    fname_json = generate_export_filename("manifest", "gold_gen_123", "json")
    assert fname_json.endswith(".json")


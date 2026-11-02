"""
tests/dashboard/test_dashboard_validator.py

Unit tests for data validator: schema contract conformance, negative value checks,
salary min/max consistency, and source distribution invariant verification.
"""
import pytest
import pandas as pd

from dashboard.data.validator import validate_gold_bundle
from dashboard.fixtures.demo_fixtures import generate_demo_gold_datasets, get_demo_manifest


def test_validator_demo_dataset_passes():
    demo_data = generate_demo_gold_datasets()
    demo_manifest = get_demo_manifest()
    report = validate_gold_bundle(demo_data, demo_manifest)
    assert report.is_valid is True
    assert len(report.errors) == 0
    assert len(report.dataset_summaries) == 10


def test_validator_detects_missing_column():
    demo_data = generate_demo_gold_datasets()
    demo_manifest = get_demo_manifest()

    # Drop required column 'posting_date' from gold_daily_hiring_trends
    demo_data["gold_daily_hiring_trends"] = demo_data["gold_daily_hiring_trends"].drop(columns=["posting_date"])

    report = validate_gold_bundle(demo_data, demo_manifest)
    assert report.is_valid is False
    assert any("Missing required columns" in err for err in report.errors)


def test_validator_detects_negative_values():
    demo_data = generate_demo_gold_datasets()
    demo_manifest = get_demo_manifest()

    # Inject negative posting count
    demo_data["gold_daily_hiring_trends"].loc[0, "total_postings"] = -5

    report = validate_gold_bundle(demo_data, demo_manifest)
    assert report.is_valid is False
    assert any("negative values" in err for err in report.errors)


def test_validator_detects_inverted_salary_range():
    demo_data = generate_demo_gold_datasets()
    demo_manifest = get_demo_manifest()

    # Inject avg_salary_min > avg_salary_max
    demo_data["gold_salary_benchmarks"].loc[0, "avg_salary_min"] = 150000.0
    demo_data["gold_salary_benchmarks"].loc[0, "avg_salary_max"] = 80000.0

    report = validate_gold_bundle(demo_data, demo_manifest)
    assert report.is_valid is False
    assert any("avg_salary_min > avg_salary_max" in err for err in report.errors)


def test_validator_detects_manifest_total_records_mismatch():
    demo_data = generate_demo_gold_datasets()
    bad_manifest = get_demo_manifest()
    # Tamper with manifest expected record count
    bad_manifest["total_records"] = 999999

    report = validate_gold_bundle(demo_data, bad_manifest)
    assert report.is_valid is False
    assert any("Source postings sum" in err for err in report.errors)

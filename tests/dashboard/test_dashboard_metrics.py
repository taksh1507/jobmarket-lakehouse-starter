"""
tests/dashboard/test_dashboard_metrics.py

Unit tests for KPI metrics engine: division-by-zero protection, null safety,
currency separation fidelity, and freshness evaluation.
"""
from datetime import datetime, timedelta, timezone
import pytest
import pandas as pd

from dashboard.data.metrics import (
    compute_freshness_status,
    compute_operational_sources_count,
    compute_quality_score_summary,
    compute_remote_percentage,
    compute_salary_benchmarks_summary,
    compute_total_postings,
    compute_unique_companies,
    compute_unique_skills,
)


def test_compute_total_postings_empty():
    assert compute_total_postings({}) == 0
    assert compute_total_postings({"gold_source_posting_distribution": pd.DataFrame()}) == 0


def test_compute_total_postings_valid():
    df = pd.DataFrame([
        {"source": "arbeitnow", "total_postings": 484},
        {"source": "remoteok", "total_postings": 120},
    ])
    assert compute_total_postings({"gold_source_posting_distribution": df}) == 604


def test_compute_unique_companies():
    assert compute_unique_companies({}) == 0
    df = pd.DataFrame([
        {"company_name": "Google", "total_postings": 10},
        {"company_name": "Amazon", "total_postings": 8},
        {"company_name": "Google", "total_postings": 2},
    ])
    assert compute_unique_companies({"gold_company_hiring_volume": df}) == 2


def test_compute_unique_skills():
    assert compute_unique_skills({}) == 0
    df = pd.DataFrame([
        {"skill_name": "Python", "demand_count": 50},
        {"skill_name": "SQL", "demand_count": 45},
        {"skill_name": "Python", "demand_count": 5},
    ])
    assert compute_unique_skills({"gold_skill_demand": df}) == 2


def test_compute_operational_sources_count():
    assert compute_operational_sources_count({}) == 0
    df = pd.DataFrame([
        {"source": "arbeitnow", "total_postings": 100},
        {"source": "remoteok", "total_postings": 50},
    ])
    assert compute_operational_sources_count({"gold_source_posting_distribution": df}) == 2


def test_compute_remote_percentage_zero_division():
    # Zero jobs should return 0.0 without ZeroDivisionError
    df = pd.DataFrame(columns=["workplace_type", "job_count"])
    assert compute_remote_percentage({"gold_remote_vs_onsite": df}) == 0.0

    df_zero = pd.DataFrame([{"workplace_type": "REMOTE", "job_count": 0}])
    assert compute_remote_percentage({"gold_remote_vs_onsite": df_zero}) == 0.0


def test_compute_remote_percentage_valid():
    df = pd.DataFrame([
        {"workplace_type": "REMOTE", "job_count": 60},
        {"workplace_type": "ONSITE", "job_count": 40},
    ])
    assert compute_remote_percentage({"gold_remote_vs_onsite": df}) == 60.0


def test_compute_freshness_status():
    now = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)

    # None -> UNKNOWN
    status, age, desc = compute_freshness_status(None, now=now)
    assert status == "UNKNOWN"
    assert age is None

    # 5 hours ago -> FRESH
    ts_fresh = now - timedelta(hours=5)
    status, age, desc = compute_freshness_status(ts_fresh, now=now)
    assert status == "FRESH"
    assert age == 5.0
    assert "Fresh" in desc

    # 30 hours ago -> AGING
    ts_aging = now - timedelta(hours=30)
    status, age, desc = compute_freshness_status(ts_aging, now=now)
    assert status == "AGING"
    assert age == 30.0
    assert "Aging" in desc

    # 100 hours ago -> STALE
    ts_stale = now - timedelta(hours=100)
    status, age, desc = compute_freshness_status(ts_stale, now=now)
    assert status == "STALE"
    assert age == 100.0
    assert "Stale" in desc


def test_compute_salary_benchmarks_summary_strict_currency():
    df = pd.DataFrame([
        {"currency": "EUR", "experience_level": "Senior", "sample_size": 20, "avg_salary_min": 70000, "avg_salary_max": 95000, "median_salary": 82500},
        {"currency": "USD", "experience_level": "Senior", "sample_size": 15, "avg_salary_min": 120000, "avg_salary_max": 160000, "median_salary": 140000},
    ])
    datasets = {"gold_salary_benchmarks": df}

    # Filter to EUR specifically
    eur_summary = compute_salary_benchmarks_summary(datasets, currency="EUR")
    assert eur_summary["available"] is True
    assert eur_summary["currency"] == "EUR"
    assert eur_summary["sample_size"] == 20
    assert eur_summary["avg_min"] == 70000.0

    # Filter to USD specifically
    usd_summary = compute_salary_benchmarks_summary(datasets, currency="USD")
    assert usd_summary["available"] is True
    assert usd_summary["currency"] == "USD"
    assert usd_summary["sample_size"] == 15
    assert usd_summary["avg_min"] == 120000.0

    # Non-existent currency
    gbp_summary = compute_salary_benchmarks_summary(datasets, currency="GBP")
    assert gbp_summary["available"] is False
    assert gbp_summary["sample_size"] == 0


def test_compute_quality_score_summary():
    df = pd.DataFrame([
        {"execution_id": "exec_1", "quality_score": 90.0, "pass_threshold": True},
        {"execution_id": "exec_2", "quality_score": 100.0, "pass_threshold": True},
    ])
    summary = compute_quality_score_summary({"gold_data_quality_trends": df})
    assert summary["latest_score"] == 100.0
    assert summary["average_score"] == 95.0
    assert summary["evaluations_count"] == 2
    assert summary["pass_rate_pct"] == 100.0
    assert summary["is_healthy"] is True


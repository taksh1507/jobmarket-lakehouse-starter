"""
tests/dashboard/test_dashboard_filters.py

Unit tests for contextual, page-specific filtering functions.
"""
from datetime import date
import pandas as pd
import pytest

from dashboard.data.filters import (
    filter_company_volume,
    filter_daily_trends,
    filter_location_distribution,
    filter_salary_benchmarks,
    filter_skill_demand,
)


def test_filter_daily_trends():
    df = pd.DataFrame([
        {"posting_date": "2026-10-01", "total_postings": 10},
        {"posting_date": "2026-10-05", "total_postings": 20},
        {"posting_date": "2026-10-10", "total_postings": 30},
    ])

    filtered = filter_daily_trends(df, start_date=date(2026, 10, 2), end_date=date(2026, 10, 8))
    assert len(filtered) == 1
    assert filtered.iloc[0]["posting_date"] == "2026-10-05"


def test_filter_company_volume():
    df = pd.DataFrame([
        {"company_name": "Acme Corp", "total_postings": 50},
        {"company_name": "Globex Inc", "total_postings": 20},
        {"company_name": "Initech", "total_postings": 5},
    ])

    # Search filter
    search_res = filter_company_volume(df, search_term="corp")
    assert len(search_res) == 1
    assert search_res.iloc[0]["company_name"] == "Acme Corp"

    # Min postings filter
    min_res = filter_company_volume(df, min_postings=10)
    assert len(min_res) == 2

    # Top N
    top_res = filter_company_volume(df, top_n=1)
    assert len(top_res) == 1
    assert top_res.iloc[0]["company_name"] == "Acme Corp"


def test_filter_skill_demand():
    df = pd.DataFrame([
        {"skill_name": "Python", "skill_category": "programming_languages", "demand_count": 100},
        {"skill_name": "FastAPI", "skill_category": "frameworks", "demand_count": 40},
        {"skill_name": "PostgreSQL", "skill_category": "databases", "demand_count": 60},
    ])

    # Category filter
    cat_res = filter_skill_demand(df, category="databases")
    assert len(cat_res) == 1
    assert cat_res.iloc[0]["skill_name"] == "PostgreSQL"

    # Search keyword filter
    search_res = filter_skill_demand(df, search_term="py")
    assert len(search_res) == 1
    assert search_res.iloc[0]["skill_name"] == "Python"


def test_filter_salary_benchmarks():
    df = pd.DataFrame([
        {"currency": "EUR", "experience_level": "Senior", "avg_salary_max": 95000},
        {"currency": "USD", "experience_level": "Senior", "avg_salary_max": 160000},
        {"currency": "EUR", "experience_level": "Entry", "avg_salary_max": 50000},
    ])

    eur_res = filter_salary_benchmarks(df, currency="EUR")
    assert len(eur_res) == 2
    assert all(eur_res["currency"] == "EUR")

    sen_res = filter_salary_benchmarks(df, currency="EUR", experience_levels=["Senior"])
    assert len(sen_res) == 1
    assert sen_res.iloc[0]["avg_salary_max"] == 95000


def test_filter_location_distribution():
    df = pd.DataFrame([
        {"location": "Berlin, Germany", "job_count": 50},
        {"location": "Munich, Germany", "job_count": 30},
        {"location": "London, UK", "job_count": 40},
    ])

    res = filter_location_distribution(df, search_term="germany", top_n=1)
    assert len(res) == 1
    assert res.iloc[0]["location"] == "Berlin, Germany"


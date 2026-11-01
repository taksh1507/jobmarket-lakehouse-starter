"""
Unit tests for Gold Analytics layer metrics, aggregations, and guardrails.
"""
from datetime import datetime, timezone
import pytest
from jobmarket.spark.gold import (
    compute_gold_daily_hiring_trends,
    compute_gold_company_hiring_volume,
    compute_gold_source_posting_distribution,
    compute_gold_remote_vs_onsite,
    compute_gold_skill_demand,
    compute_gold_salary_benchmarks,
    compute_gold_source_reliability,
    build_all_gold_datasets
)


@pytest.fixture
def sample_silver_records():
    return [
        {
            "canonical_job_id": "greenhouse:1",
            "source": "greenhouse",
            "company_name": "Acme Inc",
            "job_title": "Senior Data Engineer",
            "location": "San Francisco, CA",
            "workplace_type": "REMOTE",
            "experience_level": "SENIOR",
            "salary_min": 140000.0,
            "salary_max": 180000.0,
            "salary_currency": "USD",
            "required_skills": ["Python", "AWS", "Apache Spark"],
            "posted_at": datetime(2026, 10, 28, 12, 0, tzinfo=timezone.utc),
            "collected_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
        },
        {
            "canonical_job_id": "lever:2",
            "source": "lever",
            "company_name": "Acme Inc",
            "job_title": "Lead Cloud Architect",
            "location": "New York, NY",
            "workplace_type": "HYBRID",
            "experience_level": "LEAD",
            "salary_min": 170000.0,
            "salary_max": 220000.0,
            "salary_currency": "USD",
            "required_skills": ["AWS", "Terraform", "Kubernetes"],
            "posted_at": datetime(2026, 10, 28, 14, 0, tzinfo=timezone.utc),
            "collected_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
        },
        {
            "canonical_job_id": "arbeitnow:3",
            "source": "arbeitnow",
            "company_name": "Berlin AI",
            "job_title": "Junior Python Developer",
            "location": "Berlin, Germany",
            "workplace_type": "ON_SITE",
            "experience_level": "ENTRY",
            "salary_min": None,
            "salary_max": None,  # Missing salary
            "salary_currency": None,
            "required_skills": ["Python", "SQL"],
            "posted_at": datetime(2026, 10, 29, 9, 0, tzinfo=timezone.utc),
            "collected_at": datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc)
        }
    ]


def test_gold_daily_hiring_trends(sample_silver_records):
    daily = compute_gold_daily_hiring_trends(sample_silver_records)
    assert len(daily) == 2  # Oct 28 and Oct 29
    oct_28 = next(d for d in daily if d["posting_date"] == "2026-10-28")
    assert oct_28["total_postings"] == 2
    assert oct_28["unique_companies_count"] == 1  # Both Acme Inc
    assert oct_28["remote_postings_count"] == 1


def test_gold_salary_benchmarks_null_exclusion(sample_silver_records):
    salaries = compute_gold_salary_benchmarks(sample_silver_records)
    assert len(salaries) == 2  # SENIOR and LEAD (ENTRY has null salaries)
    for row in salaries:
        assert row["avg_salary_min"] is not None
        assert row["avg_salary_min"] > 0
        assert row["sample_size"] == 1


def test_gold_skill_demand_ranking(sample_silver_records):
    skills = compute_gold_skill_demand(sample_silver_records)
    # AWS appears in 2 jobs, Python appears in 2 jobs
    top_skills = {s["skill_name"]: s["demand_count"] for s in skills}
    assert top_skills["AWS"] == 2
    assert top_skills["Python"] == 2
    assert top_skills["Terraform"] == 1


def test_gold_remote_vs_onsite(sample_silver_records):
    remote = compute_gold_remote_vs_onsite(sample_silver_records)
    kinds = {r["workplace_type"]: r["job_count"] for r in remote}
    assert kinds["REMOTE"] == 1
    assert kinds["HYBRID"] == 1
    assert kinds["ON_SITE"] == 1


def test_build_all_gold_datasets(sample_silver_records):
    res = build_all_gold_datasets(sample_silver_records)
    assert len(res) == 10
    assert "gold_daily_hiring_trends" in res
    assert "gold_company_hiring_volume" in res
    assert "gold_salary_benchmarks" in res
    assert "gold_skill_demand" in res


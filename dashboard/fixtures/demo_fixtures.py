"""
dashboard/fixtures/demo_fixtures.py

Deterministic synthetic datasets matching the schema of all ten Gold analytical marts
for testing, offline demonstrations, and UI smoke tests (JOBMARKET_DATA_MODE=demo).
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict
import pandas as pd


def generate_demo_gold_datasets() -> Dict[str, pd.DataFrame]:
    """Generate realistic deterministic synthetic data for all 10 Gold datasets."""
    # 1. Daily Hiring Trends (Last 30 days)
    base_date = datetime(2026, 10, 3, tzinfo=timezone.utc)
    dates = [(base_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(30)]
    daily_postings = [12 + (i % 7) * 3 + (i % 3) * 2 for i in range(30)]
    remote_postings = [int(p * 0.45) for p in daily_postings]
    daily_trends_df = pd.DataFrame({
        "posting_date": dates,
        "total_postings": daily_postings,
        "unique_companies_count": [max(2, int(p * 0.6)) for p in daily_postings],
        "remote_postings_count": remote_postings,
        "remote_share_pct": [round((r / p) * 100, 2) for r, p in zip(remote_postings, daily_postings)],
    })

    # 2. Company Hiring Volume
    companies = [
        ("CloudScale Analytics", 54, 18, ["arbeitnow", "ashby"], 48, 88.89),
        ("Apex Data Systems", 42, 14, ["arbeitnow", "remotive"], 30, 71.43),
        ("Lakehouse Labs", 38, 12, ["greenhouse", "lever"], 38, 100.0),
        ("FinTech Velocity", 31, 9, ["arbeitnow"], 15, 48.39),
        ("BioHealth AI", 27, 8, ["ashby"], 20, 74.07),
        ("Quantum Media", 22, 7, ["arbeitnow", "breezy"], 18, 81.82),
        ("CyberShield Security", 19, 6, ["arbeitnow"], 10, 52.63),
        ("OmniCommerce Group", 18, 5, ["himalayas"], 18, 100.0),
        ("NextGen Logistics", 15, 4, ["smartrecruiters"], 8, 53.33),
        ("Cognitive Robotics", 14, 4, ["arbeitnow"], 14, 100.0),
    ]
    company_df = pd.DataFrame(
        companies,
        columns=[
            "company_name",
            "total_postings",
            "unique_roles_count",
            "active_sources",
            "remote_postings_count",
            "remote_pct",
        ]
    )

    # 3. Source Posting Distribution (Total: 484)
    sources = [
        ("arbeitnow", 347, 71.69),
        ("ashby", 74, 15.29),
        ("greenhouse", 19, 3.93),
        ("himalayas", 19, 3.93),
        ("remotive", 12, 2.48),
        ("lever", 10, 2.07),
        ("smartrecruiters", 2, 0.41),
        ("breezy", 1, 0.21),
    ]
    source_dist_df = pd.DataFrame(
        sources,
        columns=["source", "total_postings", "share_of_market_pct"]
    )

    # 4. Remote vs Onsite
    remote_vs_onsite_df = pd.DataFrame([
        {"workplace_type": "REMOTE", "job_count": 218, "pct_of_total": 45.04},
        {"workplace_type": "ONSITE", "job_count": 142, "pct_of_total": 29.34},
        {"workplace_type": "HYBRID", "job_count": 84, "pct_of_total": 17.36},
        {"workplace_type": "UNSPECIFIED", "job_count": 40, "pct_of_total": 8.26},
    ])

    # 5. Skill Demand
    skills = [
        (1, "Python", "Programming Languages", 298, 61.57),
        (2, "SQL", "Databases & Warehousing", 254, 52.48),
        (3, "AWS", "Cloud & Infrastructure", 212, 43.80),
        (4, "Apache Spark", "Big Data & Lakehouse", 178, 36.78),
        (5, "Apache Iceberg", "Big Data & Lakehouse", 146, 30.17),
        (6, "Docker", "Cloud & Infrastructure", 132, 27.27),
        (7, "Kubernetes", "Cloud & Infrastructure", 115, 23.76),
        (8, "Terraform", "Cloud & Infrastructure", 98, 20.25),
        (9, "dbt", "Big Data & Lakehouse", 92, 19.01),
        (10, "PostgreSQL", "Databases & Warehousing", 86, 17.77),
        (11, "Kafka", "Big Data & Lakehouse", 78, 16.12),
        (12, "Snowflake", "Databases & Warehousing", 74, 15.29),
        (13, "Git", "DevOps & Tools", 68, 14.05),
        (14, "Linux", "Cloud & Infrastructure", 62, 12.81),
        (15, "Go", "Programming Languages", 58, 11.98),
    ]
    skill_demand_df = pd.DataFrame(
        skills,
        columns=["rank", "skill_name", "skill_category", "demand_count", "job_penetration_pct"]
    )

    # 6. Location Distribution
    locations = [
        ("Remote - US", 72, 14.88),
        ("Berlin, Germany", 64, 13.22),
        ("Remote - Worldwide", 58, 11.98),
        ("Munich, Germany", 34, 7.02),
        ("London, UK", 31, 6.40),
        ("San Francisco, CA", 28, 5.79),
        ("New York, NY", 25, 5.17),
        ("Amsterdam, Netherlands", 22, 4.55),
        ("Austin, TX", 18, 3.72),
        ("Paris, France", 16, 3.31),
    ]
    location_df = pd.DataFrame(
        locations,
        columns=["location", "job_count", "pct_of_total"]
    )

    # 7. Seniority Distribution
    seniority = [
        ("SENIOR", 184, 38.02),
        ("MID", 132, 27.27),
        ("LEAD", 72, 14.88),
        ("ENTRY", 48, 9.92),
        ("EXECUTIVE", 26, 5.37),
        ("UNSPECIFIED", 22, 4.55),
    ]
    seniority_df = pd.DataFrame(
        seniority,
        columns=["experience_level", "job_count", "pct_of_total"]
    )

    # 8. Salary Benchmarks (EUR and USD separated!)
    salaries = [
        {"experience_level": "ENTRY", "currency": "EUR", "sample_size": 14, "avg_salary_min": 52000.0, "avg_salary_max": 68000.0, "median_salary": 60000.0},
        {"experience_level": "MID", "currency": "EUR", "sample_size": 28, "avg_salary_min": 72000.0, "avg_salary_max": 95000.0, "median_salary": 82000.0},
        {"experience_level": "SENIOR", "currency": "EUR", "sample_size": 36, "avg_salary_min": 98000.0, "avg_salary_max": 135000.0, "median_salary": 115000.0},
        {"experience_level": "LEAD", "currency": "EUR", "sample_size": 12, "avg_salary_min": 125000.0, "avg_salary_max": 165000.0, "median_salary": 142000.0},
        {"experience_level": "ENTRY", "currency": "USD", "sample_size": 18, "avg_salary_min": 75000.0, "avg_salary_max": 98000.0, "median_salary": 85000.0},
        {"experience_level": "MID", "currency": "USD", "sample_size": 32, "avg_salary_min": 110000.0, "avg_salary_max": 145000.0, "median_salary": 128000.0},
        {"experience_level": "SENIOR", "currency": "USD", "sample_size": 45, "avg_salary_min": 145000.0, "avg_salary_max": 195000.0, "median_salary": 168000.0},
        {"experience_level": "LEAD", "currency": "USD", "sample_size": 16, "avg_salary_min": 185000.0, "avg_salary_max": 240000.0, "median_salary": 210000.0},
    ]
    salary_df = pd.DataFrame(salaries)

    # 9. Source Reliability
    reliability = [
        ("arbeitnow", 4, 4, 100.0, 347, 4.12),
        ("ashby", 2, 2, 100.0, 74, 3.45),
        ("greenhouse", 2, 2, 100.0, 19, 2.85),
        ("himalayas", 2, 2, 100.0, 19, 2.92),
        ("remotive", 2, 2, 100.0, 12, 2.10),
        ("lever", 2, 2, 100.0, 10, 1.95),
        ("smartrecruiters", 2, 2, 100.0, 2, 1.82),
        ("breezy", 2, 2, 100.0, 1, 1.64),
    ]
    source_reliability_df = pd.DataFrame(
        reliability,
        columns=["source", "total_runs", "successful_runs", "uptime_pct", "total_records_ingested", "avg_duration_seconds"]
    )

    # 10. Data Quality Trends
    dq_records = [
        {"evaluation_date": "2026-10-30", "source": "all_sources", "quality_score": 98.4, "missing_salary_pct": 58.2, "missing_skills_pct": 2.1, "duplicate_count": 0, "pass_threshold": True},
        {"evaluation_date": "2026-10-31", "source": "all_sources", "quality_score": 99.1, "missing_salary_pct": 55.4, "missing_skills_pct": 1.8, "duplicate_count": 0, "pass_threshold": True},
        {"evaluation_date": "2026-11-01", "source": "all_sources", "quality_score": 99.7, "missing_salary_pct": 54.1, "missing_skills_pct": 1.2, "duplicate_count": 0, "pass_threshold": True},
        {"evaluation_date": "2026-11-02", "source": "arbeitnow", "quality_score": 100.0, "missing_salary_pct": 52.0, "missing_skills_pct": 0.8, "duplicate_count": 0, "pass_threshold": True},
    ]
    dq_df = pd.DataFrame(dq_records)

    return {
        "gold_daily_hiring_trends": daily_trends_df,
        "gold_company_hiring_volume": company_df,
        "gold_source_posting_distribution": source_dist_df,
        "gold_remote_vs_onsite": remote_vs_onsite_df,
        "gold_skill_demand": skill_demand_df,
        "gold_location_distribution": location_df,
        "gold_seniority_distribution": seniority_df,
        "gold_salary_benchmarks": salary_df,
        "gold_source_reliability": source_reliability_df,
        "gold_data_quality_trends": dq_df,
    }


def get_demo_manifest() -> Dict[str, Any]:
    """Return synthetic generation manifest for demo mode."""
    return {
        "generation_id": "gold_gen_demo_fixture_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "COMMITTED",
        "datasets_count": 10,
        "mode": "demo_synthetic",
        "datasets": {k: {"records_count": len(v)} for k, v in generate_demo_gold_datasets().items()}
    }


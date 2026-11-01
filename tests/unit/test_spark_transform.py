"""
Unit tests for Bronze-to-Silver PySpark transformations, deduplication, and quality auditing.
"""
from datetime import datetime, timezone
import pytest
from jobmarket.spark.transform import (
    compute_content_hash,
    extract_raw_jobs_from_payload,
    transform_single_raw_job,
    process_bronze_dataset,
    classify_skill_category
)


def test_classify_skill_category():
    assert classify_skill_category("AWS") == "Cloud & Infrastructure"
    assert classify_skill_category("PySpark") == "Big Data & Lakehouse"
    assert classify_skill_category("PostgreSQL") == "Databases & Storage"
    assert classify_skill_category("Python") == "Programming Languages"
    assert classify_skill_category("UnknownTool") == "General Technical"


def test_compute_content_hash_deterministic():
    h1 = compute_content_hash("Senior Data Engineer", "Acme", "Build pipelines", "Remote", 120000.0, 160000.0, ["Python", "AWS"])
    h2 = compute_content_hash("Senior Data Engineer", "Acme", "Build pipelines", "Remote", 120000.0, 160000.0, ["AWS", "Python"])
    h3 = compute_content_hash("Lead Data Engineer", "Acme", "Build pipelines", "Remote", 120000.0, 160000.0, ["Python", "AWS"])

    assert h1 == h2  # Order of skills should not alter hash
    assert h1 != h3  # Different title produces different hash


def test_extract_raw_jobs_all_sources():
    assert len(extract_raw_jobs_from_payload({"jobs": [{"id": 1}]}, "greenhouse")) == 1
    assert len(extract_raw_jobs_from_payload([{"id": 2}], "lever")) == 1
    assert len(extract_raw_jobs_from_payload({"jobs": [{"id": 3}]}, "ashby")) == 1
    assert len(extract_raw_jobs_from_payload({"content": [{"id": 4}]}, "smartrecruiters")) == 1
    assert len(extract_raw_jobs_from_payload([{"id": 5}], "breezy")) == 1
    assert len(extract_raw_jobs_from_payload({"jobs": [{"id": 6}]}, "himalayas")) == 1
    assert len(extract_raw_jobs_from_payload({"jobs": [{"id": 7}]}, "remotive")) == 1
    assert len(extract_raw_jobs_from_payload({"data": [{"id": 8}]}, "arbeitnow")) == 1


def test_transform_single_raw_job_valid():
    raw_greenhouse = {
        "id": 88123,
        "title": "Senior Data Engineer",
        "company_name": "Lakehouse Corp",
        "content": "<p>Experience with Python, AWS, and Apache Spark required.</p>",
        "location": {"name": "New York, NY"},
        "absolute_url": "https://boards.greenhouse.io/lakehouse/jobs/88123"
    }

    norm, err = transform_single_raw_job(raw_greenhouse, source="greenhouse", run_id="run_101")
    assert err is None
    assert norm is not None
    assert norm["canonical_job_id"] == "greenhouse:88123"
    assert norm["company_name"] == "Lakehouse Corp"
    assert norm["job_title"] == "Senior Data Engineer"
    assert "Python" in norm["required_skills"]
    assert "AWS" in norm["required_skills"]
    assert "Apache Spark" in norm["required_skills"]
    assert norm["experience_level"] == "SENIOR"


def test_transform_single_raw_job_quarantine_on_missing_id_or_title():
    # Missing source_job_id
    raw_invalid = {"title": "Engineer with no ID"}
    norm, err = transform_single_raw_job(raw_invalid, source="greenhouse", run_id="run_err")
    assert norm is None
    assert err is not None
    assert "blank" in err["error"]

    # Missing title
    raw_no_title = {"id": "12345", "title": "   "}
    norm, err = transform_single_raw_job(raw_no_title, source="lever", run_id="run_err")
    assert norm is None
    assert err is not None


def test_process_bronze_dataset_deduplication():
    # Two identical records ingested at different timestamps
    payloads = [
        {
            "collection_timestamp": "2026-11-01T10:00:00+00:00",
            "data": {"jobs": [{"id": 999, "title": "Staff Data Engineer", "company_name": "Tech Corp"}]}
        },
        {
            "collection_timestamp": "2026-11-01T11:00:00+00:00",
            "data": {"jobs": [{"id": 999, "title": "Staff Data Engineer", "company_name": "Tech Corp"}]}
        }
    ]

    res = process_bronze_dataset(payloads, source="greenhouse", run_id="run_dedup")
    assert res["raw_records_count"] == 2
    assert res["duplicate_count"] == 1
    assert res["valid_records_count"] == 1
    assert len(res["deduped_postings"]) == 1
    # Check that latest collected timestamp was preserved
    kept_job = res["deduped_postings"][0]
    assert kept_job["collected_at"] == datetime(2026, 11, 1, 11, 0, tzinfo=timezone.utc)


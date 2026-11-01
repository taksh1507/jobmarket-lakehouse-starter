"""Unit tests for UnifiedJobPosting schema and validation rules."""
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from jobmarket.models.job import (
    UnifiedJobPosting,
    EmploymentType,
    WorkplaceType,
    ExperienceLevel,
)


def test_valid_job_creation():
    job = UnifiedJobPosting(
        source="greenhouse",
        source_job_id="12345",
        company_name="Acme Corp",
        job_title="Data Engineer",
        job_description="Building modern data platforms with AWS and PySpark.",
        location="New York, NY",
        country="US",
        employment_type=EmploymentType.FULL_TIME.value,
        workplace_type=WorkplaceType.REMOTE.value,
        salary_min=120000.0,
        salary_max=160000.0,
        salary_currency="USD",
        required_skills=["AWS", "PySpark", "Python"],
        experience_level=ExperienceLevel.SENIOR.value,
        posted_at=datetime(2026, 10, 1, 10, 0, 0, tzinfo=timezone.utc),
        job_url="https://example.com/jobs/12345",
        application_url="https://example.com/apply/12345",
        source_metadata={"raw_id": 12345},
        is_inferred={"workplace_type": False, "experience_level": True}
    )

    assert job.source == "greenhouse"
    assert job.source_job_id == "12345"
    assert job.company_name == "Acme Corp"
    assert job.salary_min == 120000.0
    assert job.salary_currency == "USD"
    assert len(job.required_skills) == 3
    assert job.is_inferred["experience_level"] is True

    record = job.get_silver_record()
    assert record["source"] == "greenhouse"
    assert record["has_description"] is True
    assert record["salary_max"] == 160000.0


def test_validation_fails_on_empty_fields():
    with pytest.raises(ValidationError):
        UnifiedJobPosting(
            source="greenhouse",
            source_job_id="  ",
            company_name="Acme Corp",
            job_title="Data Engineer"
        )

    with pytest.raises(ValidationError):
        UnifiedJobPosting(
            source="greenhouse",
            source_job_id="123",
            company_name="  ",
            job_title="Data Engineer"
        )

    with pytest.raises(ValidationError):
        UnifiedJobPosting(
            source="greenhouse",
            source_job_id="123",
            company_name="Acme Corp",
            job_title=""
        )


def test_salary_consistency_validation():
    # Negative salary
    with pytest.raises(ValidationError, match="salary_min cannot be negative"):
        UnifiedJobPosting(
            source="lever",
            source_job_id="1",
            company_name="Co",
            job_title="Dev",
            salary_min=-100.0
        )

    # Min greater than max
    with pytest.raises(ValidationError, match="cannot exceed salary_max"):
        UnifiedJobPosting(
            source="lever",
            source_job_id="1",
            company_name="Co",
            job_title="Dev",
            salary_min=180000.0,
            salary_max=120000.0
        )


def test_currency_code_validation():
    # Lowercase gets converted to uppercase
    job = UnifiedJobPosting(
        source="ashby",
        source_job_id="1",
        company_name="Co",
        job_title="Dev",
        salary_currency="eur"
    )
    assert job.salary_currency == "EUR"

    # Non-3-letter gets cleaned to None
    job2 = UnifiedJobPosting(
        source="ashby",
        source_job_id="1",
        company_name="Co",
        job_title="Dev",
        salary_currency="US Dollars"
    )
    assert job2.salary_currency is None


def test_utc_datetime_conversion():
    naive_dt = datetime(2026, 10, 15, 8, 30, 0)
    job = UnifiedJobPosting(
        source="breezy",
        source_job_id="1",
        company_name="Co",
        job_title="Dev",
        posted_at=naive_dt
    )
    assert job.posted_at.tzinfo is not None
    assert job.posted_at.tzinfo == timezone.utc


"""Unit tests for DataQualityValidator and quality rules."""
from datetime import datetime, timedelta, timezone
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.quality import QualitySeverity
from jobmarket.quality.validator import DataQualityValidator


def test_validator_clean_dataset():
    validator = DataQualityValidator()
    records = [
        UnifiedJobPosting(
            source="greenhouse",
            source_job_id="job-1",
            company_name="Alpha Corp",
            job_title="Data Engineer",
            salary_min=100000,
            salary_max=120000,
            salary_currency="USD",
            job_url="https://example.com/job-1"
        ),
        UnifiedJobPosting(
            source="greenhouse",
            source_job_id="job-2",
            company_name="Alpha Corp",
            job_title="Senior Data Engineer",
            job_url="https://example.com/job-2"
        )
    ]
    report = validator.validate_dataset(records, run_id="run-01", source="greenhouse")
    assert report.total_records == 2
    assert report.passed_records == 2
    assert report.failed_records == 0
    assert report.pass_rate == 100.0
    assert report.quality_score == 100.0
    assert len(report.violations) == 0


def test_validator_detects_duplicate_ids():
    validator = DataQualityValidator()
    records = [
        UnifiedJobPosting(
            source="lever",
            source_job_id="dup-1",
            company_name="Beta Inc",
            job_title="Engineer"
        ),
        UnifiedJobPosting(
            source="lever",
            source_job_id="dup-1",
            company_name="Beta Inc",
            job_title="Engineer Duplicate"
        )
    ]
    report = validator.validate_dataset(records, run_id="run-02", source="lever")
    assert report.total_records == 2
    assert report.failed_records == 1
    assert "DQ-005" in report.violations_by_rule
    assert report.violations_by_rule["DQ-005"] == 1


def test_validator_detects_invalid_url_and_future_timestamp():
    validator = DataQualityValidator()
    future_time = datetime.now(timezone.utc) + timedelta(days=30)
    job = UnifiedJobPosting(
        source="ashby",
        source_job_id="job-bad",
        company_name="Gamma",
        job_title="Architect",
        job_url="invalid-not-a-url",
        posted_at=future_time
    )
    report = validator.validate_dataset([job], run_id="run-03", source="ashby")
    assert report.total_records == 1
    assert "DQ-003" in report.violations_by_rule
    assert "DQ-004" in report.violations_by_rule
    assert report.failed_records == 1
    assert report.pass_rate == 0.0


def test_validator_empty_dataset():
    validator = DataQualityValidator()
    report = validator.validate_dataset([], run_id="run-empty", source="test")
    assert report.total_records == 0
    assert report.pass_rate == 0.0


"""Comprehensive unit tests for S3StorageBackend using moto mock_aws."""
import json
from datetime import datetime, timezone
import boto3
import pytest
from moto import mock_aws

from jobmarket.models.verification import RawPayload
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.storage.s3 import (
    S3AccessDeniedError,
    S3BucketNotFoundError,
    S3ChecksumMismatchError,
    S3StorageBackend,
    S3StorageError,
)


@pytest.fixture
def s3_test_bucket():
    """Create a mocked in-memory S3 bucket for testing."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        bucket_name = "test-jobmarket-lakehouse"
        client.create_bucket(Bucket=bucket_name)
        yield bucket_name, client


def test_s3_upload_and_download(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    now = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    payload = RawPayload(
        source="greenhouse",
        run_id="run-unit-001",
        collected_at=now,
        request_url="https://boards-api.greenhouse.io/v1/boards/greenhouse/jobs",
        http_status=200,
        data={"jobs": [{"id": 1, "title": "Data Engineer"}]}
    )

    # 1. Test Upload
    s3_uri = storage.save_raw(payload, record_count=1, duration_seconds=0.45)
    assert s3_uri == f"s3://{bucket_name}/bronze/source=greenhouse/year=2026/month=11/day=01/run_id=run-unit-001/payload.json"

    # 2. Test Download
    downloaded_data = storage.download_raw(s3_uri)
    assert downloaded_data == payload.data

    # 3. Test Checksum verification
    expected_checksum = storage.compute_sha256(json.dumps(payload.data, indent=2, ensure_ascii=False, default=str).encode("utf-8"))
    downloaded_bytes = storage.download_object(storage.build_bronze_key("greenhouse", now, "run-unit-001"))
    actual_checksum = storage.compute_sha256(downloaded_bytes)
    assert actual_checksum == expected_checksum


def test_s3_manifest_generation(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    now = datetime(2026, 11, 1, 12, 30, 0, tzinfo=timezone.utc)
    payload = RawPayload(
        source="lever",
        run_id="run-lever-999",
        collected_at=now,
        request_url="https://api.lever.co/v0/postings/leverdemo",
        http_status=200,
        data=[{"id": "lev-1", "text": "Senior Analytics Engineer"}]
    )

    storage.save_raw(payload, record_count=1, duration_seconds=1.2)

    manifest_key = storage.build_manifest_key("lever", now, "run-lever-999")
    manifest_bytes = storage.download_object(manifest_key)
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    assert manifest["run_id"] == "run-lever-999"
    assert manifest["source"] == "lever"
    assert manifest["record_count"] == 1
    assert manifest["schema_version"] == "1.0.0"
    assert manifest["upload_status"] == "SUCCESS"
    assert manifest["http_status"] == 200
    assert "payload_checksum" in manifest
    assert "verified_at" in manifest


def test_s3_idempotent_duplicate_upload(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    now = datetime(2026, 11, 1, 14, 0, 0, tzinfo=timezone.utc)
    payload = RawPayload(
        source="ashby",
        run_id="run-dup-1",
        collected_at=now,
        request_url="https://api.ashbyhq.com",
        http_status=200,
        data={"jobs": []}
    )

    # First upload
    uri1 = storage.save_raw(payload)
    # Second upload with exact same key
    uri2 = storage.save_raw(payload)

    assert uri1 == uri2
    # Verify object is intact
    assert storage.download_raw(uri1) == {"jobs": []}


def test_s3_missing_bucket():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        storage = S3StorageBackend(bucket_name="non-existent-bucket-xyz", region_name="us-east-1", s3_client=client)

        now = datetime.now(timezone.utc)
        payload = RawPayload(
            source="test",
            run_id="r1",
            request_url="http://example.com",
            http_status=200,
            data={}
        )

        with pytest.raises(S3BucketNotFoundError):
            storage.save_raw(payload)


def test_s3_check_bucket_access(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    status = storage.check_bucket_access()
    assert status["is_accessible"] is True
    assert status["bucket"] == bucket_name

    # Check non-existent bucket
    storage_missing = S3StorageBackend(bucket_name="does-not-exist-12345", region_name="us-east-1", s3_client=client)
    status_missing = storage_missing.check_bucket_access()
    assert status_missing["is_accessible"] is False
    assert status_missing["error_code"] == "NoSuchBucket"


def test_s3_save_silver_dataset(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    job = UnifiedJobPosting(
        source="greenhouse",
        source_job_id="job-100",
        company_name="Acme",
        job_title="Lead Data Engineer"
    )

    silver_uri = storage.save_silver([job], source="greenhouse", run_id="run-silver-1")
    assert silver_uri.startswith(f"s3://{bucket_name}/silver/source=greenhouse/")

    downloaded = storage.download_raw(silver_uri)
    assert len(downloaded) == 1
    assert downloaded[0]["source_job_id"] == "job-100"


def test_s3_save_report(s3_test_bucket):
    bucket_name, client = s3_test_bucket
    storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)

    report_uri = storage.save_report("daily_health.md", "# Ingestion Health")
    assert report_uri == f"s3://{bucket_name}/logs/reports/daily_health.md"

    downloaded = storage.download_object("logs/reports/daily_health.md")
    assert downloaded.decode("utf-8") == "# Ingestion Health"


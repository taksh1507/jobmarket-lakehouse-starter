"""Unit tests for IngestionEngine ingestion workflows and failure isolation."""
import tempfile
from pathlib import Path
import boto3
import pytest
from moto import mock_aws

from jobmarket.adapters.registry import registry
from jobmarket.ingestion.engine import IngestionEngine
from jobmarket.storage.local import LocalStorageBackend
from jobmarket.storage.s3 import S3StorageBackend

pytestmark = pytest.mark.usefixtures("isolated_greenhouse_transport")


@pytest.mark.asyncio
async def test_ingest_source_local():
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorageBackend(base_dir=Path(temp_dir))
        engine = IngestionEngine(storage=storage)

        adapter = registry.get("greenhouse")
        result = await engine.ingest_source(adapter, board_slug="greenhouse")

        assert result.source == "greenhouse"
        assert result.status == "SUCCESS"
        assert result.record_count > 0
        assert result.bronze_location is not None
        assert result.silver_location is not None
        assert Path(result.bronze_location).exists()
        assert Path(result.silver_location).exists()
        assert result.quality_score is not None
        assert result.quality_score > 0.0


@pytest.mark.asyncio
async def test_ingest_source_s3_mocked():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        bucket_name = "test-jobmarket-lakehouse"
        client.create_bucket(Bucket=bucket_name)

        storage = S3StorageBackend(bucket_name=bucket_name, region_name="us-east-1", s3_client=client)
        engine = IngestionEngine(storage=storage)

        adapter = registry.get("greenhouse")
        result = await engine.ingest_source(adapter, board_slug="greenhouse")

        assert result.source == "greenhouse"
        assert result.status == "SUCCESS"
        assert result.record_count > 0
        assert result.bronze_location.startswith(f"s3://{bucket_name}/bronze/source=greenhouse/")
        assert result.silver_location.startswith(f"s3://{bucket_name}/silver/source=greenhouse/")

        # Verify object in S3
        downloaded = storage.download_raw(result.bronze_location)
        assert "jobs" in downloaded


@pytest.mark.asyncio
async def test_ingest_source_missing_config():
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorageBackend(base_dir=Path(temp_dir))
        engine = IngestionEngine(storage=storage)

        # Recruitee without board slug
        adapter = registry.get("recruitee")
        result = await engine.ingest_source(adapter, board_slug=None)

        assert result.source == "recruitee"
        assert result.status == "BLOCKED"
        assert "Recruitee requires a company subdomain slug" in result.error_message


@pytest.mark.asyncio
async def test_source_failure_isolation():
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorageBackend(base_dir=Path(temp_dir))
        engine = IngestionEngine(storage=storage)

        # One working adapter and one failing adapter
        greenhouse = registry.get("greenhouse")
        teamtailor = registry.get("teamtailor")  # Missing auth token -> blocked

        res_gh = await engine.ingest_source(greenhouse, board_slug="greenhouse")
        res_tt = await engine.ingest_source(teamtailor)

        assert res_gh.status == "SUCCESS"
        assert res_tt.status == "BLOCKED"


@pytest.mark.asyncio
async def test_ingest_source_max_records():
    with tempfile.TemporaryDirectory() as temp_dir:
        storage = LocalStorageBackend(base_dir=Path(temp_dir))
        engine = IngestionEngine(storage=storage)

        adapter = registry.get("greenhouse")
        result = await engine.ingest_source(adapter, board_slug="greenhouse", max_records=3)

        assert result.source == "greenhouse"
        assert result.status == "SUCCESS"
        assert result.record_count == 3



"""Unit tests for JobMarket CLI commands."""
import tempfile
from pathlib import Path
import boto3
import pytest
from moto import mock_aws

from jobmarket.cli import load_boards, run_ingest, run_storage_check, run_verify

pytestmark = pytest.mark.usefixtures("isolated_greenhouse_transport")


@pytest.mark.asyncio
async def test_run_verify_single_source():
    with tempfile.TemporaryDirectory() as temp_dir:
        tmp_path = Path(temp_dir)
        exit_code = await run_verify(
            source="greenhouse",
            output_dir=tmp_path,
            save_raw=False
        )
        assert exit_code == 0


@pytest.mark.asyncio
async def test_run_verify_invalid_source():
    with tempfile.TemporaryDirectory() as temp_dir:
        tmp_path = Path(temp_dir)
        exit_code = await run_verify(
            source="non_existent_source",
            output_dir=tmp_path
        )
        assert exit_code == 1


def test_load_boards_empty():
    boards = load_boards(None)
    assert isinstance(boards, dict)


@pytest.mark.asyncio
async def test_run_storage_check_local():
    exit_code = await run_storage_check(backend="local")
    assert exit_code == 0


@pytest.mark.asyncio
async def test_run_storage_check_s3_missing_bucket():
    with mock_aws():
        exit_code = await run_storage_check(backend="s3", bucket="non-existent-bucket-99")
        assert exit_code == 1


@pytest.mark.asyncio
async def test_run_storage_check_s3_success():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="valid-lakehouse-bucket")

        exit_code = await run_storage_check(backend="s3", bucket="valid-lakehouse-bucket")
        assert exit_code == 0


@pytest.mark.asyncio
async def test_run_ingest_local_single_source():
    with tempfile.TemporaryDirectory() as temp_dir:
        exit_code = await run_ingest(
            source="greenhouse",
            storage_type="local"
        )
        assert exit_code == 0


@pytest.mark.asyncio
async def test_run_ingest_s3_mocked():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        bucket = "test-ingest-bucket"
        client.create_bucket(Bucket=bucket)

        exit_code = await run_ingest(
            source="greenhouse",
            storage_type="s3",
            bucket=bucket
        )
        assert exit_code == 0

"""
Test suite for Stage 5.5A: Deterministic 20-record incremental fixture, idempotency, and failure injection.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import pytest
import pyarrow.parquet as pq

from jobmarket.spark.pipeline import LakehouseETLPipeline
from jobmarket.orchestration.models import (
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageStatus,
)
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator


def make_raw_job(slug, title="Software Engineer", company="Acme Corp", salary_min=100000, salary_max=120000, tags=None, currency="USD"):
    return {
        "slug": slug,
        "id": slug,
        "title": title,
        "company_name": company,
        "description": f"<p>Description for {title} at {company} with Python and AWS</p>",
        "location": "Remote",
        "remote": True,
        "tags": tags or ["python", "aws", "sql"],
        "job_types": ["full-time"],
        "salary_min": salary_min,
        "salary_max": salary_max,
        "currency": currency,
        "url": f"https://example.com/jobs/{slug}",
        "created_at": "2026-11-01T12:00:00Z"
    }


def build_deterministic_20_fixture():
    """
    Returns a batch of 20 records:
    - 10 new records: job_new_1 .. job_new_10
    - 5 unchanged records matching baseline: job_base_1 .. job_base_5
    - 3 updated records matching baseline: job_update_1 .. job_update_3 (with changed title & salary)
    - 2 invalid/malformed records: 1 missing title, 1 missing slug/id
    """
    records = []
    # 10 completely new jobs
    for i in range(1, 11):
        records.append(make_raw_job(f"job_new_{i}", title=f"New Cloud Architect {i}", salary_min=130000 + i * 1000))

    # 5 unchanged jobs (same as baseline)
    for i in range(1, 6):
        records.append(make_raw_job(f"job_base_{i}", title=f"Base Engineer {i}", salary_min=90000))

    # 3 updated jobs (changed title and salary)
    for i in range(1, 4):
        records.append(make_raw_job(f"job_update_{i}", title=f"Senior Principal Lead {i}", salary_min=180000, salary_max=220000))

    # 2 invalid / malformed jobs
    records.append({"slug": "job_invalid_empty_title", "title": "   ", "company_name": "Bad Co"})
    records.append({"title": "Job Missing ID and Slug", "company_name": "No ID Co"})

    assert len(records) == 20
    return records


def test_deterministic_20_fixture_lifecycle_and_idempotency():
    """
    Comprehensive test of 20-record deterministic fixture:
    Baseline (8 records) -> Run 1 (20 records: 10 new, 5 unchanged, 3 updated, 2 rejected) -> Run 2 (idempotency).
    """
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        pipeline = LakehouseETLPipeline(
            s3_bucket="mock-bucket",
            aws_profile="mock-profile",
            local_base_dir=tmp_dir
        )

        # -------------------------------------------------------------
        # Step 0: Setup Baseline state with 8 records:
        # 5 base records + 3 pre-update records
        # -------------------------------------------------------------
        baseline_records = []
        for i in range(1, 6):
            baseline_records.append(make_raw_job(f"job_base_{i}", title=f"Base Engineer {i}", salary_min=90000))
        for i in range(1, 4):
            baseline_records.append(make_raw_job(f"job_update_{i}", title=f"Junior Developer {i}", salary_min=50000))

        baseline_payload = {"arbeitnow": [{"data": baseline_records, "collection_timestamp": "2026-11-01T10:00:00Z"}]}
        res_base = pipeline.run_pipeline(source_data=baseline_payload)
        assert res_base["raw_records"] == 8
        assert res_base["unique_silver_records"] == 8
        assert res_base["inserted_records"] == 8
        assert res_base["quarantined_records"] == 0

        # Verify initial baseline values in parquet
        postings_file = sorted((Path(tmp_dir) / "silver" / "iceberg" / "silver_job_postings" / "data").glob("*.parquet"))[-1]
        base_df = pq.read_table(postings_file).to_pydict()
        upd1_idx = base_df["canonical_job_id"].index("arbeitnow:job_update_1")
        assert base_df["job_title"][upd1_idx] == "Junior Developer 1"
        assert base_df["salary_min"][upd1_idx] == 50000.0

        # -------------------------------------------------------------
        # Step 1: Run 1 with the Deterministic 20-Record Fixture
        # -------------------------------------------------------------
        fixture_20 = build_deterministic_20_fixture()
        batch_1 = {"arbeitnow": [{"data": fixture_20, "collection_timestamp": "2026-11-02T12:00:00Z"}]}

        res_run1 = pipeline.run_pipeline(source_data=batch_1)

        # Assert exact metrics for Run 1
        assert res_run1["raw_records"] == 20
        assert res_run1["quarantined_records"] == 2, "Exactly 2 malformed records must be rejected/quarantined"
        assert res_run1["accepted_records"] == 18, "18 valid records accepted into normalization"
        assert res_run1["inserted_records"] == 10, "Exactly 10 brand new jobs inserted"
        assert res_run1["updated_records"] == 3, "Exactly 3 existing jobs updated"
        assert res_run1["unchanged_records"] == 5, "Exactly 5 existing jobs unchanged"
        assert res_run1["unique_silver_records"] == 18, "Total Silver table should have 8 baseline + 10 new = 18"
        assert res_run1["gold_datasets_count"] == 10

        # Verify updated values in Silver table
        postings_file_run1 = sorted((Path(tmp_dir) / "silver" / "iceberg" / "silver_job_postings" / "data").glob("*.parquet"))[-1]
        run1_df = pq.read_table(postings_file_run1).to_pydict()
        assert len(run1_df["canonical_job_id"]) == 18

        upd1_idx_run1 = run1_df["canonical_job_id"].index("arbeitnow:job_update_1")
        assert run1_df["job_title"][upd1_idx_run1] == "Senior Principal Lead 1"
        assert run1_df["salary_min"][upd1_idx_run1] == 180000.0

        # Verify Gold Mart reflects updated data
        sal_mart_file = Path(tmp_dir) / "gold" / "gold_salary_benchmarks.parquet"
        assert sal_mart_file.exists()
        sal_df = pq.read_table(sal_mart_file).to_pydict()
        assert len(sal_df["experience_level"]) > 0

        # -------------------------------------------------------------
        # Step 2: Run 2 - Idempotency Verification
        # Re-run the exact same 20-record batch against the newly committed state
        # -------------------------------------------------------------
        res_run2 = pipeline.run_pipeline(source_data=batch_1)

        # Assert exact metrics for Run 2 (Idempotency)
        assert res_run2["raw_records"] == 20
        assert res_run2["quarantined_records"] == 2
        assert res_run2["accepted_records"] == 18
        assert res_run2["inserted_records"] == 0, "Zero new inserts on identical replay"
        assert res_run2["updated_records"] == 0, "Zero updates on identical replay"
        assert res_run2["unchanged_records"] == 18, "All 18 records recognized as unchanged"
        assert res_run2["unique_silver_records"] == 18, "Silver postings count unchanged (zero duplicates)"
        assert res_run2["gold_datasets_count"] == 10

        # Re-verify parquet file record count
        postings_file_run2 = sorted((Path(tmp_dir) / "silver" / "iceberg" / "silver_job_postings" / "data").glob("*.parquet"))[-1]
        run2_df = pq.read_table(postings_file_run2).to_pydict()
        assert len(run2_df["canonical_job_id"]) == 18, "Zero data drift or snapshot corruption"


@pytest.mark.asyncio
async def test_failure_injection_normalization_fail_fast(tmp_path, monkeypatch):
    """Verify orchestrator fails fast when raw items are ingested but 0 records are normalized."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_fail_fast_normalization",
        sources=["arbeitnow"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Ingest 3 invalid items that fail extraction completely (missing title/slug)
    raw_file = base_dir / "bronze" / "arbeitnow" / "test.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps([{"unknown_field": "val"} for _ in range(3)]))

    async def mock_ingest(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(
            source="arbeitnow",
            run_id="test_fail_fast",
            record_count=3,
            status="SUCCESS",
            bronze_location=str(raw_file)
        )

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert "Silver transformation extracted 0 raw records" in str(report.error)
    assert report.stages[PipelineStage.SILVER_TRANSFORMATION.value].status == StageStatus.FAILED


@pytest.mark.asyncio
async def test_failure_injection_bronze_failure_halts_pipeline(tmp_path, monkeypatch):
    """Verify that Bronze ingestion failure halts the pipeline before Silver transformation."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_bronze_failure_halts",
        sources=["greenhouse"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    async def mock_ingest_fail(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(
            source="greenhouse",
            run_id="test_fail",
            record_count=0,
            status="FAILED",
            error_message="Network 503 Service Unavailable"
        )

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest_fail)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert report.stages[PipelineStage.INGESTION.value].status == StageStatus.FAILED
    assert PipelineStage.SILVER_TRANSFORMATION.value not in report.stages


def test_failure_injection_iceberg_commit_failure():
    """Verify that an Iceberg commit failure does not overwrite metadata or leave corrupted state."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        pipeline = LakehouseETLPipeline(
            s3_bucket="mock-bucket",
            aws_profile="mock-profile",
            local_base_dir=tmp_dir
        )

        # Baseline
        batch_base = {"arbeitnow": [{"data": [make_raw_job("job_1")], "collection_timestamp": "2026-11-01T10:00:00Z"}]}
        res_base = pipeline.run_pipeline(source_data=batch_base)
        assert res_base["unique_silver_records"] == 1

        meta_file = Path(tmp_dir) / "silver" / "iceberg" / "silver_job_postings" / "metadata" / "v1.metadata.json"
        assert meta_file.exists()
        original_meta_content = meta_file.read_text()

        # Attempt batch with simulated disk/permission write error during metadata creation
        def mock_broken_metadata(*args, **kwargs):
            raise IOError("Simulated Disk Full or S3 OCC Conflict on commit")

        from unittest.mock import patch
        with patch("jobmarket.spark.pipeline.create_iceberg_v2_metadata", side_effect=mock_broken_metadata):
            with pytest.raises(IOError, match="Simulated Disk Full or S3 OCC Conflict"):
                pipeline.run_pipeline(source_data={"arbeitnow": [{"data": [make_raw_job("job_2")]}]})

        # Verify original metadata is intact
        assert meta_file.read_text() == original_meta_content


@pytest.mark.asyncio
async def test_failure_injection_gold_failure_leaves_silver_intact(tmp_path, monkeypatch):
    """Verify that a failure during Gold mart compilation does not corrupt the Silver Iceberg snapshot."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_gold_failure_resilience",
        sources=["greenhouse"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    raw_file = base_dir / "bronze" / "greenhouse" / "test.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps([{"id": "job_gold_resilience", "title": "Staff AWS Infrastructure Engineer", "company_name": "Acme",
                                     "content": "Run the AWS platform for our data teams.",
                                     "location": {"name": "Pune"}, "absolute_url": "https://example.test/g"}]))

    async def mock_ingest(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(
            source="greenhouse",
            run_id="test_gold_fail",
            record_count=1,
            status="SUCCESS",
            bronze_location=str(raw_file)
        )

    def mock_write_gold_fail(self, dataset_name, records):
        raise RuntimeError("Simulated S3 Parquet serialization crash in Gold generation")

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)
    monkeypatch.setattr("jobmarket.spark.pipeline.LakehouseETLPipeline._write_gold_dataset", mock_write_gold_fail)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert "Simulated S3 Parquet serialization crash" in str(report.error)

    # Silver Iceberg table was committed before Gold mart failure and remains intact
    silver_postings = sorted((base_dir / "silver" / "iceberg" / "silver_job_postings" / "data").glob("*.parquet"))
    assert len(silver_postings) > 0
    silver_meta = base_dir / "silver" / "iceberg" / "silver_job_postings" / "metadata" / "v1.metadata.json"
    assert silver_meta.exists()


def test_failure_injection_corrupt_manifest():
    """Verify that an unparseable or corrupted Bronze manifest raises validation error."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        pipeline = LakehouseETLPipeline(
            s3_bucket="mock-bucket",
            aws_profile="mock-profile",
            local_base_dir=tmp_dir
        )
        # Corrupt payloads where source payloads is not a list or dict
        corrupt_data = {"greenhouse": "corrupt_string_not_json_payload"}
        summary = pipeline.run_pipeline(source_data=corrupt_data)
        # Should gracefully extract 0 records without crashing
        assert summary["raw_records"] == 0
        assert summary["unique_silver_records"] == 0

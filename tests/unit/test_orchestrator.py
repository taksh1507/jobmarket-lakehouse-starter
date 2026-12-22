"""
Unit tests for Pipeline Orchestration, Checkpointing, and Gatekeeping.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import pytest

from jobmarket.config.settings import settings
from jobmarket.orchestration.checkpoint import CheckpointManager
from jobmarket.orchestration.models import (
    PipelineMetricsSummary,
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageExecutionRecord,
    StageStatus,
)
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator
from jobmarket.storage.s3 import S3StorageBackend


@pytest.fixture
def temp_dirs(tmp_path):
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()
    return cp_dir, rep_dir, base_dir


def test_checkpoint_manager_lifecycle(temp_dirs):
    cp_dir, _, _ = temp_dirs
    mgr = CheckpointManager(checkpoint_dir=str(cp_dir))

    cfg = PipelineRunConfig(run_id="test_run_123")
    report = PipelineRunReport(run_id="test_run_123", status="FAILED", config=cfg)

    # Save checkpoint
    saved_path = mgr.save_checkpoint(report, intermediate_state={"step": "bronze_complete"})
    assert saved_path.exists()

    # Load checkpoint
    loaded = mgr.load_checkpoint("test_run_123")
    assert loaded is not None
    assert loaded["report"]["run_id"] == "test_run_123"
    assert loaded["report"]["status"] == "FAILED"
    assert loaded["state"]["step"] == "bronze_complete"

    # Verify resume check
    assert mgr.can_resume("test_run_123") is True
    assert mgr.can_resume("non_existent_run") is False

    # List checkpoints
    listed = mgr.list_checkpoints()
    assert len(listed) == 1
    assert listed[0]["run_id"] == "test_run_123"


@pytest.mark.asyncio
async def test_orchestrator_dry_run(temp_dirs):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_dry_run_001",
        sources=["greenhouse", "himalayas"],
        dry_run=True
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    report = await orch.execute()

    assert report.status == "DRY_RUN_COMPLETED"
    assert PipelineStage.INGESTION.value in report.stages
    assert report.stages[PipelineStage.INGESTION.value].status == StageStatus.SUCCESS
    assert PipelineStage.SILVER_TRANSFORMATION.value in report.stages
    assert report.stages[PipelineStage.SILVER_TRANSFORMATION.value].status == StageStatus.SUCCESS
    assert PipelineStage.GOLD_MARTS.value in report.stages
    assert report.stages[PipelineStage.GOLD_MARTS.value].status == StageStatus.SUCCESS
    assert report.metrics.quality_gate_passed is True

    # Check report file was written
    rep_file = rep_dir / f"pipeline_run_{cfg.run_id}.json"
    assert rep_file.exists()


@pytest.mark.asyncio
async def test_quality_gate_failure_halts_pipeline(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    # Require 99% quality score
    cfg = PipelineRunConfig(
        run_id="test_quality_fail_run",
        dry_run=False,
        quality_score_threshold=99.0
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Mock low quality score
    async def mock_ingest(rep, state):
        pass

    def mock_silver(rep, state):
        state["quality_records"] = [{"quality_score": 60.0}]
        rec = StageExecutionRecord(stage=PipelineStage.SILVER_TRANSFORMATION, status=StageStatus.SUCCESS)
        rep.stages[PipelineStage.SILVER_TRANSFORMATION.value] = rec

    monkeypatch.setattr(orch, "_should_run_stage", lambda r, s: True)
    monkeypatch.setattr(orch, "_run_stage_ingestion", mock_ingest)
    monkeypatch.setattr(orch, "_run_stage_bronze_storage", lambda r, s: None)
    monkeypatch.setattr(orch, "_run_stage_input_validation", lambda r, s: None)
    monkeypatch.setattr(orch, "_run_stage_silver_transformation", mock_silver)

    report = await orch.execute()

    # Must be FAILED due to quality gate
    assert report.status == "FAILED"
    assert report.metrics.quality_gate_passed is False
    assert report.stages[PipelineStage.DATA_QUALITY.value].status == StageStatus.FAILED
    # GOLD_MARTS should never execute
    assert PipelineStage.GOLD_MARTS.value not in report.stages


@pytest.mark.asyncio
async def test_partial_failure_source_isolation(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_isolation_run",
        sources=["greenhouse", "himalayas"],
        dry_run=False,
        max_retries=1
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Ingestion mock where greenhouse succeeds but himalayas fails
    async def mock_ingest(self, adapter, *args, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        if adapter.name == "greenhouse":
            return IngestionResult(source="greenhouse", run_id="test_run", record_count=10, status="SUCCESS")
        raise RuntimeError("Simulated API 500 Network Timeout")

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)

    state = {}
    report = PipelineRunReport(run_id=cfg.run_id, config=cfg)
    await orch._run_stage_ingestion(report, state)

    # Confirm isolated failure
    assert "greenhouse" in report.metrics.successful_sources
    assert "himalayas" in report.metrics.failed_sources
    assert report.stages[PipelineStage.INGESTION.value].status == StageStatus.SUCCESS


@pytest.mark.asyncio
async def test_resumption_skips_successful_stages(temp_dirs):
    cp_dir, rep_dir, base_dir = temp_dirs

    # Create previous checkpoint where Ingestion & Bronze are already SUCCESS
    cfg = PipelineRunConfig(run_id="resumable_run_999", dry_run=True)
    report = PipelineRunReport(run_id="resumable_run_999", status="FAILED", config=cfg)
    report.stages[PipelineStage.INGESTION.value] = StageExecutionRecord(
        stage=PipelineStage.INGESTION, status=StageStatus.SUCCESS
    )
    report.stages[PipelineStage.BRONZE_STORAGE.value] = StageExecutionRecord(
        stage=PipelineStage.BRONZE_STORAGE, status=StageStatus.SUCCESS
    )

    mgr = CheckpointManager(checkpoint_dir=str(cp_dir))
    mgr.save_checkpoint(report, intermediate_state={"raw_payloads": {"greenhouse": [{"id": "1"}]}})

    # Now execute with resume
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    resumed_report = await orch.execute(resume_run_id="resumable_run_999")

    # Ingestion should have been skipped
    assert resumed_report.status == "DRY_RUN_COMPLETED"
    assert resumed_report.stages[PipelineStage.INPUT_VALIDATION.value].status == StageStatus.SUCCESS
    assert resumed_report.stages[PipelineStage.SILVER_TRANSFORMATION.value].status == StageStatus.SUCCESS


@pytest.mark.asyncio
async def test_max_records_per_source_bounding(temp_dirs):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_bounded_run_001",
        sources=["arbeitnow"],
        max_records_per_source=3,
        dry_run=True
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    report = await orch.execute()
    assert report.status == "DRY_RUN_COMPLETED"
    assert report.metrics.raw_records_count == 3
    assert report.stages[PipelineStage.INGESTION.value].records_processed == 3


def test_orchestrator_explicit_bucket_configuration(temp_dirs):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_explicit_bucket",
        storage_type="s3",
        bucket_name="my-explicit-bucket",
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    assert orch._resolve_s3_bucket() == "my-explicit-bucket"
    assert isinstance(orch.storage, S3StorageBackend)
    assert orch.storage.bucket_name == "my-explicit-bucket"


def test_orchestrator_settings_based_bucket_configuration(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    monkeypatch.setattr(settings, "s3_lakehouse_bucket", "settings-canonical-bucket")

    cfg = PipelineRunConfig(
        run_id="test_settings_bucket",
        storage_type="s3",
        bucket_name=None,
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    assert orch._resolve_s3_bucket() == "settings-canonical-bucket"
    assert isinstance(orch.storage, S3StorageBackend)
    assert orch.storage.bucket_name == "settings-canonical-bucket"


def test_orchestrator_missing_bucket_raises_configuration_error(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    monkeypatch.setattr(settings, "s3_lakehouse_bucket", None)

    cfg = PipelineRunConfig(
        run_id="test_missing_bucket",
        storage_type="s3",
        bucket_name=None,
        dry_run=False
    )
    with pytest.raises(ValueError, match="S3 storage requested, but no bucket configured"):
        PipelineOrchestrator(
            config=cfg,
            checkpoint_dir=str(cp_dir),
            reports_dir=str(rep_dir),
            base_dir=str(base_dir)
        )


@pytest.mark.asyncio
async def test_cli_orchestrate_bucket_propagation(monkeypatch):
    from jobmarket.cli import run_orchestrate

    captured_cfg = None

    class MockOrchestrator:
        def __init__(self, config, **kwargs):
            nonlocal captured_cfg
            captured_cfg = config

        async def execute(self, resume_run_id=None):
            from jobmarket.orchestration.models import PipelineRunReport
            return PipelineRunReport(run_id=captured_cfg.run_id, status="SUCCESS", config=captured_cfg)

    monkeypatch.setattr("jobmarket.orchestration.pipeline_orchestrator.PipelineOrchestrator", MockOrchestrator)

    exit_code = await run_orchestrate(
        action="run",
        sources=["arbeitnow"],
        storage="s3",
        bucket="cli-propagated-bucket",
        dry_run=True,
        max_records=20
    )

    assert exit_code == 0
    assert captured_cfg is not None
    assert captured_cfg.bucket_name == "cli-propagated-bucket"
    assert captured_cfg.storage_type == "s3"
    assert captured_cfg.max_records_per_source == 20


@pytest.mark.asyncio
async def test_pipeline_fails_when_silver_iceberg_commit_fails(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_iceberg_fail_run",
        sources=["greenhouse"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Mock ingestion to provide raw data
    raw_file = base_dir / "bronze" / "greenhouse" / "test.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps([{"id": "job_1", "title": "Software Engineer"}]))

    async def mock_ingest(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(source="greenhouse", run_id="test_run", record_count=1, status="SUCCESS", bronze_location=str(raw_file))

    def mock_run_pipeline(self, source_data=None):
        raise RuntimeError("Simulated Iceberg Catalog Commit Failure")

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)
    monkeypatch.setattr("jobmarket.spark.pipeline.LakehouseETLPipeline.run_pipeline", mock_run_pipeline)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert "Simulated Iceberg Catalog Commit Failure" in str(report.error)


@pytest.mark.asyncio
async def test_pipeline_fails_when_gold_publication_fails(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_gold_fail_run",
        sources=["greenhouse"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Mock ingestion to provide raw data
    raw_file = base_dir / "bronze" / "greenhouse" / "test.json"
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text(json.dumps([{"id": "job_1", "title": "Software Engineer"}]))

    async def mock_ingest(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(source="greenhouse", run_id="test_run", record_count=1, status="SUCCESS", bronze_location=str(raw_file))

    def mock_run_pipeline(self, source_data=None):
        return {
            "raw_records": 1,
            "unique_silver_records": 1,
            "duplicate_records": 0,
            "skills_records": 1,
            "quality_records": [{"quality_score": 100.0}],
            "iceberg_tables_created": ["silver_job_postings"]
        }

    def mock_write_gold(self, dataset_name, records):
        raise RuntimeError("Simulated Gold Mart Publication Failure")

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)
    monkeypatch.setattr("jobmarket.spark.pipeline.LakehouseETLPipeline.run_pipeline", mock_run_pipeline)
    monkeypatch.setattr("jobmarket.spark.pipeline.LakehouseETLPipeline._write_gold_dataset", mock_write_gold)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert "Simulated Gold Mart Publication Failure" in str(report.error)


@pytest.mark.asyncio
async def test_pipeline_cannot_report_success_on_empty_input_validation(temp_dirs, monkeypatch):
    cp_dir, rep_dir, base_dir = temp_dirs

    cfg = PipelineRunConfig(
        run_id="test_empty_val_run",
        sources=["greenhouse"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Ingestion returns 0 records
    async def mock_ingest(self, adapter, **kwargs):
        from jobmarket.ingestion.engine import IngestionResult
        return IngestionResult(source="greenhouse", run_id="test_run", record_count=0, status="SUCCESS", bronze_location=None)

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest)

    report = await orch.execute()
    assert report.status == "FAILED"
    assert "Input validation stage failed" in str(report.error)



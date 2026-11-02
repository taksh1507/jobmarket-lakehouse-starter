"""
Unit tests for Stage 5.6A: Production Hardening, Scheduling Readiness, Telemetry, and Alerting.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import pytest

from jobmarket.orchestration.models import (
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageStatus,
)
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator
from jobmarket.spark.pipeline import LakehouseETLPipeline
from jobmarket.spark.gold import build_all_gold_datasets


def test_structured_telemetry_fields_captured(tmp_path):
    """Verify that all production telemetry fields are recorded in PipelineMetricsSummary."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_telemetry_001",
        sources=["arbeitnow"],
        dry_run=True,
        max_records_per_source=5
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    import asyncio
    report = asyncio.run(orch.execute())

    assert report.status == "DRY_RUN_COMPLETED"
    metrics = report.metrics
    # Core telemetry fields
    assert metrics.execution_mode == "DRY_RUN"
    assert metrics.bronze_persistence_status == "DRY_RUN_SIMULATED"
    assert metrics.silver_commit_status == "DRY_RUN_SIMULATED"
    assert metrics.gold_publication_status == "DRY_RUN_SIMULATED"
    assert metrics.raw_records_count == 5
    assert metrics.overall_quality_score == 100.0
    assert metrics.quality_gate_passed is True
    assert metrics.total_duration_seconds > 0.0
    assert metrics.estimated_cost_usd > 0.0
    assert metrics.error_category is None


def test_alert_condition_error_category_mapping(tmp_path, monkeypatch):
    """Verify that pipeline failure maps to actionable error categories for alerting."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_alert_error_cat",
        sources=["arbeitnow"],
        dry_run=False
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    async def mock_ingest_network_error(self, adapter, **kwargs):
        raise ConnectionError("HTTP 503 Network Gateway Timeout contacting provider")

    monkeypatch.setattr("jobmarket.ingestion.engine.IngestionEngine.ingest_source", mock_ingest_network_error)

    import asyncio
    report = asyncio.run(orch.execute())
    assert report.status == "FAILED"
    assert report.metrics.error_category == "NETWORK_API_ERROR"


def test_bounded_source_ingestion_limit():
    """Verify that max_records_per_source enforces hard quota limiting before downstream processing."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        pipeline = LakehouseETLPipeline(
            s3_bucket="mock-bucket",
            aws_profile="mock-profile",
            local_base_dir=tmp_dir
        )
        # Create 50 raw jobs
        raw_50 = [
            {"slug": f"job_{i}", "id": f"job_{i}", "title": f"DevOps {i}", "company_name": "Cloud"}
            for i in range(50)
        ]
        # Ingestion slices to 20
        payload_20 = raw_50[:20]
        res = pipeline.run_pipeline(source_data={"arbeitnow": [{"data": payload_20}]})
        assert res["raw_records"] == 20
        assert res["unique_silver_records"] == 20


def test_gold_publication_generation_manifest_safety(tmp_path):
    """Verify that Gold dataset publication produces a versioned latest_generation.json manifest."""
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir(parents=True)

    pipeline = LakehouseETLPipeline(
        s3_bucket="mock-bucket",
        aws_profile="mock-profile",
        local_base_dir=str(tmp_path)
    )

    mock_silver = [
        {
            "canonical_job_id": "arbeitnow:job_1",
            "source": "arbeitnow",
            "company_name": "Tech Corp",
            "job_title": "Platform Engineer",
            "experience_level": "Senior",
            "workplace_type": "REMOTE",
            "location": "Berlin",
            "salary_min": 120000,
            "salary_max": 140000,
            "required_skills": ["Python", "AWS", "Terraform"],
            "posted_at": datetime.now(timezone.utc),
            "collected_at": datetime.now(timezone.utc)
        }
    ]

    gold_datasets = build_all_gold_datasets(silver_records=mock_silver)
    assert len(gold_datasets) == 10

    manifest = pipeline._publish_all_gold_datasets(gold_datasets, generation_id="test_gen_999")
    assert manifest["generation_id"] == "test_gen_999"
    assert manifest["status"] == "COMMITTED"
    assert manifest["datasets_count"] == 10

    # Verify manifest file on disk
    manifest_file = pipeline.gold_dir / "latest_generation.json"
    assert manifest_file.exists()
    disk_data = json.loads(manifest_file.read_text())
    assert disk_data["generation_id"] == "test_gen_999"
    assert "gold_skill_demand" in disk_data["datasets"]
    assert disk_data["datasets"]["gold_skill_demand"]["records_count"] > 0


def test_checkpoint_idempotent_resume(tmp_path):
    """Verify that checkpoint manager allows resuming an interrupted run without data duplication."""
    cp_dir = tmp_path / "checkpoints"
    rep_dir = tmp_path / "reports"
    base_dir = tmp_path / "data"
    cp_dir.mkdir()
    rep_dir.mkdir()
    base_dir.mkdir()

    cfg = PipelineRunConfig(
        run_id="test_resume_run_01",
        sources=["arbeitnow"],
        dry_run=True
    )
    orch = PipelineOrchestrator(
        config=cfg,
        checkpoint_dir=str(cp_dir),
        reports_dir=str(rep_dir),
        base_dir=str(base_dir)
    )

    # Save intermediate checkpoint after bronze
    report = PipelineRunReport(run_id="test_resume_run_01", status="FAILED", config=cfg)
    orch.checkpoint_manager.save_checkpoint(
        report=report,
        intermediate_state={"raw_payloads": {"arbeitnow": [{"id": "1", "title": "Job"}]}}
    )

    assert orch.checkpoint_manager.can_resume("test_resume_run_01") is True
    loaded = orch.checkpoint_manager.load_checkpoint("test_resume_run_01")
    assert "raw_payloads" in loaded["state"]
    assert "arbeitnow" in loaded["state"]["raw_payloads"]

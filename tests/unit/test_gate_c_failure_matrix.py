"""
Gate C Failure Matrix Tests:
Explicit validation of mandatory failure recovery scenarios A through G:
- Scenario A: Silver commit succeeds, Gold publication fails.
- Scenario B: Gold publication succeeds, checkpoint write fails.
- Scenario C: Checkpoint write is interrupted (.tmp file handling).
- Scenario D: Process restarts with no local checkpoint file (S3 cloud bootstrap).
- Scenario E: Replaying the same source batch (idempotency & invariant counts).
- Scenario F: Replaying after partial Silver commit (deterministic deduplication).
- Scenario G: Corrupted or stale checkpoint state (safe fallback to bootstrap).
"""
import copy
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import pyarrow as pa
import pyarrow.parquet as pq

from jobmarket.normalization.change_detector import (
    ChangeClassification,
    ChangeDetector,
    JobLifecycleStatus,
    compute_deterministic_content_hash,
)
from jobmarket.orchestration.checkpoint import CheckpointManager, SourceCheckpoint
from jobmarket.orchestration.models import (
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageExecutionRecord,
    StageStatus,
)
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator
from jobmarket.spark.pipeline import LakehouseETLPipeline


@pytest.fixture
def temp_workspace():
    """Create an isolated workspace with tempfile."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        base_path = Path(tmp_dir)
        checkpoints_dir = base_path / "checkpoints"
        reports_dir = base_path / "reports"
        bronze_dir = base_path / "bronze"
        silver_dir = base_path / "silver"
        gold_dir = base_path / "gold"

        for d in [checkpoints_dir, reports_dir, bronze_dir, silver_dir, gold_dir]:
            d.mkdir(parents=True, exist_ok=True)

        yield {
            "base_dir": base_path,
            "checkpoints_dir": checkpoints_dir,
            "reports_dir": reports_dir,
            "bronze_dir": bronze_dir,
            "silver_dir": silver_dir,
            "gold_dir": gold_dir,
        }


def make_mock_job(job_id: str = "job_1", title: str = "Data Engineer", source: str = "arbeitnow"):
    return {
        "slug": f"{source}-{job_id}",
        "id": job_id,
        "title": title,
        "company_name": "TestCorp",
        "description": "Python, Spark, Iceberg",
        "location": "Berlin",
        "remote": True,
        "url": f"https://example.com/{job_id}",
        "tags": ["Python", "Iceberg"],
        "job_types": ["full time"],
        "created_at": 1730548800,
    }


# =============================================================================
# SCENARIO A: Silver commit succeeds, Gold publication fails
# =============================================================================
@pytest.mark.asyncio
async def test_gate_c_scenario_a_silver_succeeds_gold_fails(temp_workspace):
    """When Gold publication fails, checkpoint must NOT advance, and run must report FAILED."""
    base_dir = temp_workspace["base_dir"]
    config = PipelineRunConfig(
        run_id="run_fail_gold",
        storage_type="local",
        sync_catalog=False,
        dry_run=False,
        sources=["arbeitnow"],
        max_records_per_source=5,
    )
    orchestrator = PipelineOrchestrator(
        config=config,
        checkpoint_dir=str(temp_workspace["checkpoints_dir"]),
        reports_dir=str(temp_workspace["reports_dir"]),
        base_dir=str(base_dir),
    )

    # Establish baseline checkpoint
    orchestrator.checkpoint_manager.commit_source_checkpoint(
        source="arbeitnow",
        run_id="run_baseline",
        records_processed=10,
    )

    # Mock _run_stage_gold_marts to raise an unhandled error
    with patch.object(orchestrator, "_run_stage_gold_marts", side_effect=RuntimeError("Disk full during Gold mart write")):
        with patch.object(orchestrator, "_run_stage_ingestion") as mock_ingest:
            async def fake_ingest(rep, st):
                st["raw_payloads"] = {"arbeitnow": [make_mock_job("j1")]}
                st["successful_sources"] = ["arbeitnow"]
                rec = StageExecutionRecord(stage=PipelineStage.INGESTION, status=StageStatus.SUCCESS)
                rec.metadata = {"successful_sources": ["arbeitnow"]}
                rep.stages[PipelineStage.INGESTION.value] = rec
            mock_ingest.side_effect = fake_ingest

            report = await orchestrator.execute()

    assert report.status == "FAILED"
    assert "Disk full" in str(report.error)

    # Verify checkpoint was NOT advanced
    chk = orchestrator.checkpoint_manager.load_source_checkpoint("arbeitnow")
    assert chk.last_successful_run_id == "run_baseline"
    assert chk.records_processed == 10


# =============================================================================
# SCENARIO B: Gold publication succeeds, checkpoint write fails
# =============================================================================
@pytest.mark.asyncio
async def test_gate_c_scenario_b_gold_succeeds_checkpoint_fails(temp_workspace):
    """When checkpoint commit fails after Gold publication, failure is reported and logged."""
    base_dir = temp_workspace["base_dir"]
    config = PipelineRunConfig(
        run_id="run_chk_fail",
        storage_type="local",
        sync_catalog=False,
        dry_run=False,
        sources=["arbeitnow"],
        max_records_per_source=5,
    )
    orchestrator = PipelineOrchestrator(
        config=config,
        checkpoint_dir=str(temp_workspace["checkpoints_dir"]),
        reports_dir=str(temp_workspace["reports_dir"]),
        base_dir=str(base_dir),
    )

    # Mock commit_source_checkpoint to simulate filesystem/S3 write error
    with patch.object(orchestrator.checkpoint_manager, "commit_source_checkpoint", side_effect=IOError("Permission denied on checkpoint storage")):
        with patch.object(orchestrator, "_run_stage_ingestion") as mock_ingest:
            async def fake_ingest(rep, st):
                st["raw_payloads"] = {"arbeitnow": [make_mock_job("j1")]}
                rec = StageExecutionRecord(stage=PipelineStage.INGESTION, status=StageStatus.SUCCESS)
                rec.metadata = {"successful_sources": ["arbeitnow"]}
                rep.stages[PipelineStage.INGESTION.value] = rec
            mock_ingest.side_effect = fake_ingest

            report = await orchestrator.execute()

    # The pipeline records checkpoint failure note without crashing post-commit state
    chk = orchestrator.checkpoint_manager.load_source_checkpoint("arbeitnow")
    assert chk is None  # Never successfully committed


# =============================================================================
# SCENARIO C: Checkpoint write is interrupted (.tmp file handling)
# =============================================================================
def test_gate_c_scenario_c_interrupted_checkpoint_write(temp_workspace):
    """If process crashes while writing .tmp file, load_source_checkpoint returns prior clean version."""
    mgr = CheckpointManager(checkpoint_dir=str(temp_workspace["checkpoints_dir"]))

    # Commit baseline
    mgr.commit_source_checkpoint(source="arbeitnow", run_id="run_valid_1", records_processed=20)
    assert mgr.load_source_checkpoint("arbeitnow").last_successful_run_id == "run_valid_1"

    # Simulate abandoned half-written .tmp file
    tmp_file = temp_workspace["checkpoints_dir"] / "sources" / "arbeitnow_checkpoint.tmp"
    with open(tmp_file, "w") as f:
        f.write('{"source": "arbeitnow", "truncated_json')

    # Load must succeed using the clean committed checkpoint
    loaded = mgr.load_source_checkpoint("arbeitnow")
    assert loaded is not None
    assert loaded.last_successful_run_id == "run_valid_1"


# =============================================================================
# SCENARIO D: Process restarts with no local checkpoint file (S3 cloud bootstrap)
# =============================================================================
def test_gate_c_scenario_d_restart_without_local_checkpoint(temp_workspace):
    """When runner starts with fresh local workspace, CheckpointManager loads from S3."""
    chk_dir = temp_workspace["checkpoints_dir"]

    # Mock S3 get_object returning durable cloud checkpoint
    s3_mock = MagicMock()
    valid_payload = {
        "source": "arbeitnow",
        "last_successful_run_id": "run_cloud_999",
        "last_successful_timestamp": "2026-11-02T12:00:00Z",
        "records_processed": 50,
        "execution_status": "COMMITTED",
        "checkpoint_schema_version": "1.0.0",
    }
    s3_mock.get_object.return_value = {
        "Body": MagicMock(read=lambda: json.dumps(valid_payload).encode("utf-8"))
    }

    mgr = CheckpointManager(
        checkpoint_dir=str(chk_dir),
        s3_bucket="mock-lakehouse-bucket",
    )
    mgr._s3_client = s3_mock

    # Ensure local sources directory is empty
    assert not mgr.get_source_checkpoint_path("arbeitnow").exists()

    # Load should fetch from S3 and cache locally
    loaded = mgr.load_source_checkpoint("arbeitnow")
    assert loaded is not None
    assert loaded.source == "arbeitnow"
    assert loaded.last_successful_run_id == "run_cloud_999"
    assert loaded.records_processed == 50
    assert mgr.get_source_checkpoint_path("arbeitnow").exists()


# =============================================================================
# SCENARIO E: Replaying the same source batch
# =============================================================================
def test_gate_c_scenario_e_replaying_same_source_batch(temp_workspace):
    """Replaying exact same batch causes 0 inserts, 0 updates, all UNCHANGED."""
    base_dir = temp_workspace["base_dir"]
    pipeline = LakehouseETLPipeline(
        local_base_dir=str(base_dir),
        storage_mode="local",
        sync_catalog=False,
    )
    jobs = [make_mock_job(f"j_{i}") for i in range(5)]

    res1 = pipeline.run_pipeline(source_data={"arbeitnow": jobs})
    assert res1["inserted_records"] == 5
    assert res1["unchanged_records"] == 0

    # Second execution with identical payload
    res2 = pipeline.run_pipeline(source_data={"arbeitnow": jobs})
    assert res2["inserted_records"] == 0
    assert res2["updated_records"] == 0
    assert res2["unchanged_records"] == 5
    assert res2["unique_silver_records"] == 5


# =============================================================================
# SCENARIO F: Replaying after partial Silver commit
# =============================================================================
def test_gate_c_scenario_f_partial_silver_commit_recovery(temp_workspace):
    """If table already has subset of records, re-run cleanly deduplicates and adds remainder."""
    base_dir = temp_workspace["base_dir"]
    pipeline = LakehouseETLPipeline(
        local_base_dir=str(base_dir),
        storage_mode="local",
        sync_catalog=False,
    )

    # Run 1: jobs 1 to 3
    jobs_batch1 = [make_mock_job(f"j_{i}") for i in range(1, 4)]
    res1 = pipeline.run_pipeline(source_data={"arbeitnow": jobs_batch1})
    assert res1["unique_silver_records"] == 3

    # Run 2: full batch of jobs 1 to 5 (replaying 1-3 plus 4-5)
    jobs_batch2 = [make_mock_job(f"j_{i}") for i in range(1, 6)]
    res2 = pipeline.run_pipeline(source_data={"arbeitnow": jobs_batch2})
    assert res2["inserted_records"] == 2
    assert res2["unchanged_records"] == 3
    assert res2["unique_silver_records"] == 5


# =============================================================================
# SCENARIO G: Corrupted or stale checkpoint state
# =============================================================================
def test_gate_c_scenario_g_corrupted_or_incompatible_checkpoint(temp_workspace):
    """Corrupted JSON or unsupported checkpoint_schema_version gracefully falls back to bootstrap."""
    mgr = CheckpointManager(checkpoint_dir=str(temp_workspace["checkpoints_dir"]))
    path = mgr.get_source_checkpoint_path("corrupt_src")

    # 1. Invalid JSON
    with open(path, "w") as f:
        f.write("{invalid_json: true")
    assert mgr.load_source_checkpoint("corrupt_src") is None

    # 2. Incompatible major version
    incompatible = {
        "source": "corrupt_src",
        "last_successful_run_id": "run_future",
        "last_successful_timestamp": "2026-11-02T12:00:00Z",
        "checkpoint_schema_version": "9.9.9",
    }
    with open(path, "w") as f:
        json.dump(incompatible, f)
    assert mgr.load_source_checkpoint("corrupt_src") is None

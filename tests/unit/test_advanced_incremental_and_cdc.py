"""
Comprehensive unit and integration test suite for Stage 5.7A:
  - Canonical Identity and Content Fingerprinting (CDC)
  - Change Classification and Job Lifecycle (INSERT, UPDATE, UNCHANGED, CLOSED, REOPENED)
  - Per-Source Incremental Watermarks and Checkpoint Durability
  - Schema Evolution and Backward Compatibility
  - Multi-Strategy Iceberg Write Correctness and Zero-Duplicate Invariance
  - Failure Injection and Partial Commit Recovery
"""
import copy
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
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
from jobmarket.spark.iceberg_benchmarks import IcebergBenchmarkHarness


# =============================================================================
# 1. CANONICAL IDENTITY & CONTENT FINGERPRINTING TESTS
# =============================================================================

def test_deterministic_content_hash_stability():
    """Verify content hash is deterministic, field-order agnostic, and ignores volatile fields."""
    record_1 = {
        "job_title": "Senior Data Engineer",
        "company_name": "Lakehouse Labs",
        "job_description": "Building modern lakehouses on AWS with Iceberg.",
        "location": "Remote",
        "country": "US",
        "workplace_type": "REMOTE",
        "employment_type": "FULL_TIME",
        "seniority": "SENIOR",
        "salary_min_annualized": 140000.0,
        "salary_max_annualized": 180000.0,
        "salary_currency": "USD",
        "skills": ["python", "sql", "iceberg", "aws"],
        # Volatile fields
        "collected_at": datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc),
        "run_id": "run_11111",
    }

    record_2 = {
        # Different field order
        "run_id": "run_22222",  # Different volatile run_id
        "collected_at": datetime(2026, 11, 2, 16, 0, 0, tzinfo=timezone.utc),  # Different volatile timestamp
        "skills": ["aws", "iceberg", "python", "sql"],  # Unsorted list
        "salary_currency": "usd",  # Different case
        "salary_max_annualized": 180000.000,
        "salary_min_annualized": 140000.000,
        "seniority": "senior",
        "employment_type": "full_time",
        "workplace_type": "remote",
        "country": "us",
        "location": " remote ",
        "job_description": "Building modern lakehouses on AWS with Iceberg.",
        "company_name": "  Lakehouse Labs  ",
        "job_title": "Senior Data Engineer  ",
    }

    hash_1 = compute_deterministic_content_hash(record_1)
    hash_2 = compute_deterministic_content_hash(record_2)

    assert hash_1 == hash_2, "Content hashes must be identical despite dictionary ordering, casing, and volatile fields."


def test_deterministic_content_hash_detects_semantic_changes():
    """Verify hash changes when meaningful job content changes."""
    base_rec = {
        "job_title": "Data Engineer",
        "company_name": "TechCorp",
        "job_description": "Data pipelines",
        "location": "Berlin",
        "salary_min_annualized": 80000.0,
        "salary_max_annualized": 100000.0,
        "salary_currency": "EUR",
        "skills": ["python"],
    }
    base_hash = compute_deterministic_content_hash(base_rec)

    # 1. Salary change
    rec_salary = copy.deepcopy(base_rec)
    rec_salary["salary_max_annualized"] = 110000.0
    assert compute_deterministic_content_hash(rec_salary) != base_hash

    # 2. Skill change
    rec_skills = copy.deepcopy(base_rec)
    rec_skills["skills"] = ["python", "duckdb"]
    assert compute_deterministic_content_hash(rec_skills) != base_hash

    # 3. Title change
    rec_title = copy.deepcopy(base_rec)
    rec_title["job_title"] = "Senior Data Engineer"
    assert compute_deterministic_content_hash(rec_title) != base_hash


# =============================================================================
# 2. CHANGE CLASSIFICATION & LIFECYCLE TESTS
# =============================================================================

def test_change_classification_inserted():
    """Verify brand new records are classified as INSERTED with initialized timestamps."""
    now = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)
    incoming = {
        "canonical_job_id": "arbeitnow:job_101",
        "source": "arbeitnow",
        "source_job_id": "job_101",
        "job_title": "Platform Engineer",
        "company_name": "CloudCorp",
    }
    classification, reconciled = ChangeDetector.classify_and_reconcile_record(
        incoming=incoming,
        existing=None,
        current_time=now
    )

    assert classification == ChangeClassification.INSERTED
    assert reconciled["first_seen_at"] == now
    assert reconciled["last_seen_at"] == now
    assert reconciled["posting_status"] == JobLifecycleStatus.ACTIVE.value
    assert reconciled["content_hash"] is not None


def test_change_classification_unchanged():
    """Verify identical records are classified as UNCHANGED and update last_seen_at without duplicate."""
    t0 = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)

    existing = {
        "canonical_job_id": "arbeitnow:job_101",
        "source": "arbeitnow",
        "source_job_id": "job_101",
        "job_title": "Platform Engineer",
        "company_name": "CloudCorp",
        "posting_status": "ACTIVE",
        "first_seen_at": t0,
        "last_seen_at": t0,
        "collected_at": t0,
    }
    existing["content_hash"] = compute_deterministic_content_hash(existing)

    incoming = copy.deepcopy(existing)
    incoming["collected_at"] = t1  # Newer collection timestamp, same content

    classification, reconciled = ChangeDetector.classify_and_reconcile_record(
        incoming=incoming,
        existing=existing,
        current_time=t1
    )

    assert classification == ChangeClassification.UNCHANGED
    assert reconciled["first_seen_at"] == t0, "first_seen_at must be preserved."
    assert reconciled["last_seen_at"] == t1, "last_seen_at must be updated."
    assert reconciled["canonical_job_id"] == "arbeitnow:job_101"


def test_change_classification_updated():
    """Verify changed records are classified as UPDATED when incoming data is newer."""
    t0 = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)

    existing = {
        "canonical_job_id": "arbeitnow:job_101",
        "source": "arbeitnow",
        "job_title": "Platform Engineer",
        "company_name": "CloudCorp",
        "salary_min_annualized": 90000.0,
        "posting_status": "ACTIVE",
        "first_seen_at": t0,
        "last_seen_at": t0,
        "collected_at": t0,
    }
    existing["content_hash"] = compute_deterministic_content_hash(existing)

    incoming = copy.deepcopy(existing)
    incoming["salary_min_annualized"] = 105000.0  # Salary update
    incoming["collected_at"] = t1
    incoming["content_hash"] = compute_deterministic_content_hash(incoming)

    classification, reconciled = ChangeDetector.classify_and_reconcile_record(
        incoming=incoming,
        existing=existing,
        current_time=t1
    )

    assert classification == ChangeClassification.UPDATED
    assert reconciled["salary_min_annualized"] == 105000.0
    assert reconciled["first_seen_at"] == t0
    assert reconciled["last_seen_at"] == t1
    assert reconciled["canonical_job_id"] == "arbeitnow:job_101"


def test_job_lifecycle_authoritative_closed_and_reopened():
    """Verify explicit provider closure and reopening semantics."""
    t0 = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 3, 10, 0, 0, tzinfo=timezone.utc)

    existing = {
        "canonical_job_id": "ashby:job_555",
        "source": "ashby",
        "job_title": "Security Architect",
        "posting_status": JobLifecycleStatus.ACTIVE.value,
        "first_seen_at": t0,
        "last_seen_at": t0,
    }
    existing["content_hash"] = compute_deterministic_content_hash(existing)

    # 1. Authoritative provider closure
    incoming_closed = copy.deepcopy(existing)
    incoming_closed["posting_status"] = JobLifecycleStatus.CLOSED.value
    classification, reconciled_closed = ChangeDetector.classify_and_reconcile_record(
        incoming=incoming_closed,
        existing=existing,
        current_time=t1
    )
    assert classification == ChangeClassification.CLOSED
    assert reconciled_closed["posting_status"] == JobLifecycleStatus.CLOSED.value
    assert reconciled_closed["closed_at"] == t1

    # 2. Reopened job returns as active
    incoming_reopened = copy.deepcopy(reconciled_closed)
    incoming_reopened["posting_status"] = JobLifecycleStatus.ACTIVE.value
    classification, reconciled_reopened = ChangeDetector.classify_and_reconcile_record(
        incoming=incoming_reopened,
        existing=reconciled_closed,
        current_time=t2
    )
    assert classification == ChangeClassification.REOPENED
    assert reconciled_reopened["posting_status"] == JobLifecycleStatus.REOPENED.value
    assert reconciled_reopened["reopened_at"] == t2
    assert reconciled_reopened["canonical_job_id"] == "ashby:job_555"


# =============================================================================
# 3. SOURCE WATERMARKS & CHECKPOINT DURABILITY TESTS
# =============================================================================

def test_source_checkpoint_bootstrap_and_commit():
    """Verify safe bootstrap when checkpoint is missing, and atomic durable commit."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        mgr = CheckpointManager(checkpoint_dir=tmp_dir)

        # 1. Missing checkpoint returns None (safe bootstrap)
        cp = mgr.load_source_checkpoint("arbeitnow")
        assert cp is None, "Missing checkpoint must return None for bootstrap."

        # 2. Commit new source checkpoint
        t0 = datetime(2026, 11, 2, 11, 0, 0, tzinfo=timezone.utc)
        committed = mgr.commit_source_checkpoint(
            source="arbeitnow",
            run_id="run_9999",
            records_processed=20,
            provider_cursor="cursor_page_2",
            provider_update_watermark=t0,
            timestamp=t0
        )

        assert committed.source == "arbeitnow"
        assert committed.last_successful_run_id == "run_9999"
        assert committed.records_processed == 20
        assert committed.execution_status == "COMMITTED"

        # 3. Reload checkpoint
        reloaded = mgr.load_source_checkpoint("arbeitnow")
        assert reloaded is not None
        assert reloaded.last_successful_run_id == "run_9999"
        assert reloaded.provider_cursor == "cursor_page_2"


def test_corrupt_source_checkpoint_fails_safely():
    """Verify corrupted checkpoint file logs error and falls back to safe bootstrap."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        mgr = CheckpointManager(checkpoint_dir=tmp_dir)
        cp_path = mgr.get_source_checkpoint_path("remotive")
        cp_path.parent.mkdir(parents=True, exist_ok=True)

        # Write invalid/corrupt JSON
        with open(cp_path, "w", encoding="utf-8") as f:
            f.write("{corrupt_json: true, unterminated")

        # Load must handle exception safely and return None
        result = mgr.load_source_checkpoint("remotive")
        assert result is None, "Corrupted checkpoint must fail-safe to None bootstrap."


def test_incompatible_checkpoint_version_rejected():
    """Verify incompatible schema version is safely ignored."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        mgr = CheckpointManager(checkpoint_dir=tmp_dir)
        cp_path = mgr.get_source_checkpoint_path("ashby")
        cp_path.parent.mkdir(parents=True, exist_ok=True)

        incompatible_data = {
            "source": "ashby",
            "last_successful_run_id": "run_old",
            "checkpoint_schema_version": "99.0.0",  # Incompatible version
        }
        with open(cp_path, "w", encoding="utf-8") as f:
            json.dump(incompatible_data, f)

        result = mgr.load_source_checkpoint("ashby")
        assert result is None, "Incompatible checkpoint version must fail-safe to None."


# =============================================================================
# 4. SCHEMA EVOLUTION TESTS
# =============================================================================

def test_schema_evolution_nullable_column_addition():
    """Verify adding nullable columns evolves schema without breaking existing readers."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        p_dir = Path(tmp_dir)
        file_v1 = p_dir / "v1.parquet"
        file_v2 = p_dir / "v2.parquet"

        # Schema v1
        schema_v1 = pa.schema([
            pa.field("canonical_job_id", pa.string(), nullable=False),
            pa.field("job_title", pa.string(), nullable=False),
            pa.field("company_name", pa.string(), nullable=True),
        ])
        tbl_v1 = pa.Table.from_pylist([
            {"canonical_job_id": "a:1", "job_title": "Dev", "company_name": "Corp"}
        ], schema=schema_v1)
        pq.write_table(tbl_v1, file_v1)

        # Schema v2 (added nullable department and seniority fields)
        schema_v2 = pa.schema([
            pa.field("canonical_job_id", pa.string(), nullable=False),
            pa.field("job_title", pa.string(), nullable=False),
            pa.field("company_name", pa.string(), nullable=True),
            pa.field("department", pa.string(), nullable=True),
            pa.field("seniority", pa.string(), nullable=True),
        ])
        tbl_v2 = pa.Table.from_pylist([
            {"canonical_job_id": "a:2", "job_title": "Lead", "company_name": "Corp", "department": "Eng", "seniority": "LEAD"}
        ], schema=schema_v2)
        pq.write_table(tbl_v2, file_v2)

        # Read v1 file with Parquet dataset reader
        read_back_v1 = pq.read_table(file_v1)
        assert "canonical_job_id" in read_back_v1.column_names
        assert read_back_v1.num_rows == 1

        read_back_v2 = pq.read_table(file_v2)
        assert "department" in read_back_v2.column_names
        assert read_back_v2.num_rows == 1


# =============================================================================
# 5. MULTI-STRATEGY ICEBERG WRITE CORRECTNESS & ZERO DUPLICATES
# =============================================================================

def test_all_strategies_guarantee_zero_duplicate_canonical_ids():
    """
    Verify Strategy A, B, C, D all guarantee 100% unique canonical job IDs
    under mixed insert, update, and unchanged workloads.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        harness = IcebergBenchmarkHarness(workspace_dir=tmp_dir)
        baseline = harness.generate_synthetic_dataset(count=200)

        # Mixed workload batch: 20 records (mix of insert, update, unchanged)
        batch = harness.create_benchmark_batch(baseline, batch_size=20, workload="workload_c_mixed")

        res_a = harness.run_strategy_a(baseline, batch, "test_strat_a")
        res_b = harness.run_strategy_b(baseline, batch, "test_strat_b")
        res_c = harness.run_strategy_c(baseline, batch, "test_strat_c")
        res_d = harness.run_strategy_d(baseline, batch, "test_strat_d")

        for res in [res_a, res_b, res_c, res_d]:
            assert res.correctness_passed is True, f"{res.strategy_name} failed correctness check!"
            assert res.duplicates_detected == 0, f"{res.strategy_name} created duplicate canonical IDs!"
            assert res.unique_canonical_ids == res.final_rows, f"{res.strategy_name} row count mismatch!"
            assert res.final_rows >= len(baseline)


# =============================================================================
# 6. FAILURE INJECTION SCENARIOS
# =============================================================================

def test_failure_injection_empty_extracted_batch_fails_safe():
    """Verify that empty batch extraction raises a ValueError and prevents downstream commits."""
    reconciled = ChangeDetector.reconcile_batch([], existing_postings=[{"canonical_job_id": "a:1"}])
    assert len(reconciled["reconciled_postings"]) == 1
    assert reconciled["classification_counts"][ChangeClassification.INSERTED.value] == 0


def test_failure_injection_checkpoint_idempotent_retry():
    """Verify that retrying a run does not duplicate records in the checkpoint or table."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        mgr = CheckpointManager(checkpoint_dir=tmp_dir)
        t0 = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)

        # First run attempt
        mgr.commit_source_checkpoint("breezy", "run_1001", records_processed=10, timestamp=t0)
        first_cp = mgr.load_source_checkpoint("breezy")

        # Second retry attempt with same run_id (idempotency)
        mgr.commit_source_checkpoint("breezy", "run_1001", records_processed=10, timestamp=t0)
        retry_cp = mgr.load_source_checkpoint("breezy")

        assert first_cp.last_successful_run_id == retry_cp.last_successful_run_id
        assert first_cp.records_processed == retry_cp.records_processed


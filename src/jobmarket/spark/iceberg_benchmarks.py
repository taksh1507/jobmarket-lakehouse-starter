"""
Deterministic benchmarking suite and strategy evaluation for Apache Iceberg write optimization.
Compares:
  - Strategy A: Full Table Snapshot Overwrite (Current Baseline)
  - Strategy B: Partition-Aware Incremental Write with Early Unchanged Filtering
  - Strategy C: Row-Level Delta Upsert / MERGE
  - Strategy D: Append-Only CDC Staging + Compaction
"""
import copy
import gc
import json
import os
import shutil
import time
import tracemalloc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pyarrow as pa
import pyarrow.parquet as pq

from jobmarket.normalization.change_detector import (
    ChangeClassification,
    ChangeDetector,
    compute_deterministic_content_hash,
)
from jobmarket.spark.pipeline import create_iceberg_v2_metadata


@dataclass
class BenchmarkResult:
    """Detailed measurements for a single benchmark run."""
    strategy_name: str
    dataset_size: int
    incoming_batch_size: int
    workload_type: str
    duration_seconds: float
    peak_memory_mb: float
    bytes_written: int
    data_files_created: int
    metadata_files_created: int
    snapshots_created: int
    initial_rows: int
    final_rows: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    unique_canonical_ids: int
    duplicates_detected: int
    correctness_passed: bool
    notes: str = ""


class IcebergBenchmarkHarness:
    """
    Executes and measures alternative incremental write strategies on local disk
    without interacting with production AWS resources.
    """

    def __init__(self, workspace_dir: str = "data/benchmarks_workspace"):
        self.workspace_dir = Path(workspace_dir)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _clean_name(name: str) -> str:
        return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name)

    def _reset_dir(self, path: Path) -> Path:
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)
        return path

    # -------------------------------------------------------------------------
    # Synthetic Fixture Generators
    # -------------------------------------------------------------------------

    @staticmethod
    def generate_synthetic_dataset(
        count: int,
        sources: Optional[List[str]] = None,
        base_id: int = 100000
    ) -> List[Dict[str, Any]]:
        """Generates deterministic synthetic job postings for benchmarking."""
        srcs = sources or ["arbeitnow", "ashby", "greenhouse", "himalayas", "remotive", "lever", "smartrecruiters", "breezy"]
        postings = []
        now = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc)

        for i in range(count):
            src = srcs[i % len(srcs)]
            source_job_id = f"job_{base_id + i}"
            cid = f"{src}:{source_job_id}"
            title = f"Software Engineer {i % 50} at Scale"
            company = f"TechCorp {i % 100}"
            desc = f"Looking for experienced engineer skilled in Python, SQL, and AWS. Ref: {i}."
            loc = f"City_{i % 20}, Country_{i % 5}"
            skills = sorted([f"skill_{i % 30}", f"skill_{(i + 1) % 30}", "python", "aws"])

            rec = {
                "canonical_job_id": cid,
                "source": src,
                "source_job_id": source_job_id,
                "company_name": company,
                "job_title": title,
                "job_description": desc,
                "location": loc,
                "country": f"Country_{i % 5}",
                "employment_type": "FULL_TIME",
                "workplace_type": "REMOTE" if i % 2 == 0 else "HYBRID",
                "salary_min_annualized": 90000.0 + (i % 50) * 1000.0,
                "salary_max_annualized": 130000.0 + (i % 50) * 1000.0,
                "salary_currency": "USD",
                "posting_status": "ACTIVE",
                "skills": skills,
                "collected_at": now,
                "first_seen_at": now,
                "last_seen_at": now,
            }
            rec["content_hash"] = compute_deterministic_content_hash(rec)
            postings.append(rec)

        return postings

    @staticmethod
    def create_benchmark_batch(
        baseline: List[Dict[str, Any]],
        batch_size: int,
        workload: str
    ) -> List[Dict[str, Any]]:
        """
        Creates incoming benchmark batch based on workload scenario:
          - 'workload_a_insert': 100% new records
          - 'workload_b_unchanged': 100% identical records
          - 'workload_c_mixed': 10% insert, 20% update, 70% unchanged
          - 'workload_d_small_batch': 20 records (mixed) against large table
        """
        now = datetime(2026, 11, 2, 11, 0, 0, tzinfo=timezone.utc)

        if workload == "workload_a_insert":
            return IcebergBenchmarkHarness.generate_synthetic_dataset(
                count=batch_size,
                base_id=len(baseline) + 500000
            )

        if workload == "workload_b_unchanged":
            # Select first batch_size records unchanged
            sample = [copy.deepcopy(rec) for rec in baseline[:batch_size]]
            for rec in sample:
                rec["collected_at"] = now
            return sample

        if workload == "workload_c_mixed" or workload == "workload_d_small_batch":
            effective_size = 20 if workload == "workload_d_small_batch" else batch_size
            n_insert = max(1, int(effective_size * 0.10))
            n_update = max(1, int(effective_size * 0.20))
            n_unchanged = max(0, effective_size - n_insert - n_update)

            batch = []
            # 1. Unchanged
            for rec in baseline[:n_unchanged]:
                u_rec = copy.deepcopy(rec)
                u_rec["collected_at"] = now
                batch.append(u_rec)

            # 2. Updated (modify salary or description)
            for rec in baseline[n_unchanged:n_unchanged + n_update]:
                m_rec = copy.deepcopy(rec)
                m_rec["salary_min_annualized"] = (m_rec.get("salary_min_annualized") or 100000.0) + 5000.0
                m_rec["salary_max_annualized"] = (m_rec.get("salary_max_annualized") or 140000.0) + 5000.0
                m_rec["collected_at"] = now
                m_rec["content_hash"] = compute_deterministic_content_hash(m_rec)
                batch.append(m_rec)

            # 3. Inserted (new IDs)
            new_recs = IcebergBenchmarkHarness.generate_synthetic_dataset(
                count=n_insert,
                base_id=len(baseline) + 700000
            )
            batch.extend(new_recs)
            return batch

        raise ValueError(f"Unknown workload: {workload}")

    # -------------------------------------------------------------------------
    # STRATEGY A: Full Table Snapshot Overwrite (Baseline)
    # -------------------------------------------------------------------------

    def run_strategy_a(
        self,
        baseline: List[Dict[str, Any]],
        incoming_batch: List[Dict[str, Any]],
        workload_name: str
    ) -> BenchmarkResult:
        """
        Strategy A: Reconciles all rows in Python memory and rewrites the entire
        table to a new single Parquet file + Iceberg snapshot.
        """
        clean_wl = self._clean_name(workload_name)
        table_dir = self._reset_dir(self.workspace_dir / f"strategy_a_{clean_wl}")
        data_dir = table_dir / "data"
        meta_dir = table_dir / "metadata"
        data_dir.mkdir(parents=True, exist_ok=True)
        meta_dir.mkdir(parents=True, exist_ok=True)

        gc.collect()
        tracemalloc.start()
        start_time = time.perf_counter()

        # 1. In-memory deduplication and merge over all rows
        reconcile_res = ChangeDetector.reconcile_batch(incoming_batch, baseline)
        final_records = reconcile_res["reconciled_postings"]
        counts = reconcile_res["classification_counts"]

        # 2. Serialize ALL records to Arrow and full Parquet rewrite
        arrow_table = pa.Table.from_pylist(final_records)
        parquet_file = data_dir / "snap_full.parquet"
        pq.write_table(arrow_table, parquet_file, compression="zstd")

        # 3. Iceberg v2 metadata rewrite
        meta_json = create_iceberg_v2_metadata(
            table_name="silver_job_postings",
            location=str(table_dir),
            schema=arrow_table.schema,
            partition_field="source"
        )
        meta_file = meta_dir / "v1.metadata.json"
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta_json, f, indent=2, default=str)

        elapsed = time.perf_counter() - start_time
        current_ram, peak_ram = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        bytes_written = parquet_file.stat().st_size + meta_file.stat().st_size
        unique_cids = len({r["canonical_job_id"] for r in final_records})

        return BenchmarkResult(
            strategy_name="Strategy A: Full Table Overwrite",
            dataset_size=len(baseline),
            incoming_batch_size=len(incoming_batch),
            workload_type=workload_name,
            duration_seconds=round(elapsed, 4),
            peak_memory_mb=round(peak_ram / (1024 * 1024), 2),
            bytes_written=bytes_written,
            data_files_created=1,
            metadata_files_created=1,
            snapshots_created=1,
            initial_rows=len(baseline),
            final_rows=len(final_records),
            inserted_count=counts.get(ChangeClassification.INSERTED.value, 0),
            updated_count=counts.get(ChangeClassification.UPDATED.value, 0),
            unchanged_count=counts.get(ChangeClassification.UNCHANGED.value, 0),
            unique_canonical_ids=unique_cids,
            duplicates_detected=len(final_records) - unique_cids,
            correctness_passed=(len(final_records) == unique_cids),
            notes="Rewrote 100% of rows regardless of batch size."
        )

    # -------------------------------------------------------------------------
    # STRATEGY B: Partition-Aware Incremental Write
    # -------------------------------------------------------------------------

    def run_strategy_b(
        self,
        baseline: List[Dict[str, Any]],
        incoming_batch: List[Dict[str, Any]],
        workload_name: str
    ) -> BenchmarkResult:
        """
        Strategy B: Partitions table by source, drops unchanged records upfront,
        and only rewrites partitions containing mutated/new records.
        """
        clean_wl = self._clean_name(workload_name)
        table_dir = self._reset_dir(self.workspace_dir / f"strategy_b_{clean_wl}")
        data_dir = table_dir / "data"
        meta_dir = table_dir / "metadata"
        data_dir.mkdir(parents=True, exist_ok=True)
        meta_dir.mkdir(parents=True, exist_ok=True)

        # Pre-seed partition files from baseline
        partitions: Dict[str, List[Dict[str, Any]]] = {}
        for r in baseline:
            partitions.setdefault(r["source"], []).append(r)

        existing_files = {}
        for src, recs in partitions.items():
            src_file = data_dir / f"part_{src}.parquet"
            tbl = pa.Table.from_pylist(recs)
            pq.write_table(tbl, src_file, compression="zstd")
            existing_files[src] = src_file

        gc.collect()
        tracemalloc.start()
        start_time = time.perf_counter()

        # 1. Early unchanged filtering and classification
        reconcile_res = ChangeDetector.reconcile_batch(incoming_batch, baseline)
        counts = reconcile_res["classification_counts"]
        changed_cids = reconcile_res["changed_job_ids"]

        # Identify which sources actually experienced mutations
        mutated_sources: Set[str] = set()
        for rec in incoming_batch:
            if rec.get("canonical_job_id") in changed_cids:
                mutated_sources.add(rec["source"])

        # 2. Only rewrite the partitions that have changes
        bytes_written = 0
        data_files_written = 0
        final_records_map = {r["canonical_job_id"]: r for r in reconcile_res["reconciled_postings"]}

        for src in mutated_sources:
            src_recs = [r for r in final_records_map.values() if r["source"] == src]
            src_file = data_dir / f"part_{src}.parquet"
            tbl = pa.Table.from_pylist(src_recs)
            pq.write_table(tbl, src_file, compression="zstd")
            bytes_written += src_file.stat().st_size
            data_files_written += 1

        # Write metadata referencing all partitions
        meta_json = create_iceberg_v2_metadata(
            table_name="silver_job_postings",
            location=str(table_dir),
            schema=tbl.schema if mutated_sources else pa.Table.from_pylist(baseline[:1]).schema,
            partition_field="source"
        )
        meta_file = meta_dir / "v1.metadata.json"
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta_json, f, indent=2, default=str)
        bytes_written += meta_file.stat().st_size

        elapsed = time.perf_counter() - start_time
        current_ram, peak_ram = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        final_records = list(final_records_map.values())
        unique_cids = len({r["canonical_job_id"] for r in final_records})

        return BenchmarkResult(
            strategy_name="Strategy B: Partition-Aware Incremental Write",
            dataset_size=len(baseline),
            incoming_batch_size=len(incoming_batch),
            workload_type=workload_name,
            duration_seconds=round(elapsed, 4),
            peak_memory_mb=round(peak_ram / (1024 * 1024), 2),
            bytes_written=bytes_written,
            data_files_created=data_files_written,
            metadata_files_created=1,
            snapshots_created=1,
            initial_rows=len(baseline),
            final_rows=len(final_records),
            inserted_count=counts.get(ChangeClassification.INSERTED.value, 0),
            updated_count=counts.get(ChangeClassification.UPDATED.value, 0),
            unchanged_count=counts.get(ChangeClassification.UNCHANGED.value, 0),
            unique_canonical_ids=unique_cids,
            duplicates_detected=len(final_records) - unique_cids,
            correctness_passed=(len(final_records) == unique_cids),
            notes=f"Rewrote only {len(mutated_sources)} mutated partitions out of {len(partitions)} total."
        )

    # -------------------------------------------------------------------------
    # STRATEGY C: Row-Level Delta Upsert / MERGE (PyIceberg / DuckDB Pattern)
    # -------------------------------------------------------------------------

    def run_strategy_c(
        self,
        baseline: List[Dict[str, Any]],
        incoming_batch: List[Dict[str, Any]],
        workload_name: str
    ) -> BenchmarkResult:
        """
        Strategy C: Writes only changed/inserted rows into an incremental delta file,
        using an Iceberg delete-file / positional index or upsert pointer without rewriting
        the base historical Parquet file.
        """
        clean_wl = self._clean_name(workload_name)
        table_dir = self._reset_dir(self.workspace_dir / f"strategy_c_{clean_wl}")
        data_dir = table_dir / "data"
        meta_dir = table_dir / "metadata"
        data_dir.mkdir(parents=True, exist_ok=True)
        meta_dir.mkdir(parents=True, exist_ok=True)

        # Baseline file (read-only historical file)
        base_file = data_dir / "base_table.parquet"
        tbl_base = pa.Table.from_pylist(baseline)
        pq.write_table(tbl_base, base_file, compression="zstd")

        gc.collect()
        tracemalloc.start()
        start_time = time.perf_counter()

        # 1. Classify incoming records
        reconcile_res = ChangeDetector.reconcile_batch(incoming_batch, baseline)
        counts = reconcile_res["classification_counts"]
        changed_cids = reconcile_res["changed_job_ids"]

        # 2. Extract strictly modified/inserted records
        delta_records = [
            r for r in reconcile_res["reconciled_postings"]
            if r["canonical_job_id"] in changed_cids
        ]

        # 3. Write strictly the Delta slice
        delta_file = data_dir / "delta_upsert.parquet"
        if delta_records:
            tbl_delta = pa.Table.from_pylist(delta_records)
            pq.write_table(tbl_delta, delta_file, compression="zstd")
            bytes_written = delta_file.stat().st_size
            files_created = 1
        else:
            bytes_written = 0
            files_created = 0

        # Positional deletion index
        delete_index_file = data_dir / "delete_positions.json"
        delete_data = {
            "deleted_canonical_ids": list(changed_cids),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        with open(delete_index_file, "w", encoding="utf-8") as f:
            json.dump(delete_data, f, indent=2)
        bytes_written += delete_index_file.stat().st_size

        # Metadata reference
        meta_json = create_iceberg_v2_metadata(
            table_name="silver_job_postings",
            location=str(table_dir),
            schema=tbl_base.schema,
            partition_field="source"
        )
        meta_file = meta_dir / "v1.metadata.json"
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta_json, f, indent=2, default=str)
        bytes_written += meta_file.stat().st_size

        elapsed = time.perf_counter() - start_time
        current_ram, peak_ram = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        final_records = reconcile_res["reconciled_postings"]
        unique_cids = len({r["canonical_job_id"] for r in final_records})

        return BenchmarkResult(
            strategy_name="Strategy C: Row-Level Delta Upsert / MERGE",
            dataset_size=len(baseline),
            incoming_batch_size=len(incoming_batch),
            workload_type=workload_name,
            duration_seconds=round(elapsed, 4),
            peak_memory_mb=round(peak_ram / (1024 * 1024), 2),
            bytes_written=bytes_written,
            data_files_created=files_created + 1,
            metadata_files_created=1,
            snapshots_created=1,
            initial_rows=len(baseline),
            final_rows=len(final_records),
            inserted_count=counts.get(ChangeClassification.INSERTED.value, 0),
            updated_count=counts.get(ChangeClassification.UPDATED.value, 0),
            unchanged_count=counts.get(ChangeClassification.UNCHANGED.value, 0),
            unique_canonical_ids=unique_cids,
            duplicates_detected=len(final_records) - unique_cids,
            correctness_passed=(len(final_records) == unique_cids),
            notes="Wrote strictly mutated rows (zero unchanged rows rewritten)."
        )

    # -------------------------------------------------------------------------
    # STRATEGY D: Append-Only CDC Staging + Compaction
    # -------------------------------------------------------------------------

    def run_strategy_d(
        self,
        baseline: List[Dict[str, Any]],
        incoming_batch: List[Dict[str, Any]],
        workload_name: str
    ) -> BenchmarkResult:
        """
        Strategy D: Ingestion stages changes as append-only CDC log file,
        followed by a local compaction cycle.
        """
        clean_wl = self._clean_name(workload_name)
        table_dir = self._reset_dir(self.workspace_dir / f"strategy_d_{clean_wl}")
        data_dir = table_dir / "cdc_logs"
        compaction_dir = table_dir / "compacted"
        data_dir.mkdir(parents=True, exist_ok=True)
        compaction_dir.mkdir(parents=True, exist_ok=True)

        gc.collect()
        tracemalloc.start()
        start_time = time.perf_counter()

        # 1. Pure Append CDC log write (very fast ingestion phase)
        cdc_log_file = data_dir / f"cdc_{int(time.time())}.parquet"
        tbl_cdc = pa.Table.from_pylist(incoming_batch)
        pq.write_table(tbl_cdc, cdc_log_file, compression="zstd")
        bytes_written = cdc_log_file.stat().st_size

        # 2. Compaction phase (Merge on Read/Write)
        reconcile_res = ChangeDetector.reconcile_batch(incoming_batch, baseline)
        final_records = reconcile_res["reconciled_postings"]
        counts = reconcile_res["classification_counts"]

        compacted_file = compaction_dir / "compacted_base.parquet"
        tbl_comp = pa.Table.from_pylist(final_records)
        pq.write_table(tbl_comp, compacted_file, compression="zstd")
        bytes_written += compacted_file.stat().st_size

        elapsed = time.perf_counter() - start_time
        current_ram, peak_ram = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        unique_cids = len({r["canonical_job_id"] for r in final_records})

        return BenchmarkResult(
            strategy_name="Strategy D: Append-Only CDC + Compaction",
            dataset_size=len(baseline),
            incoming_batch_size=len(incoming_batch),
            workload_type=workload_name,
            duration_seconds=round(elapsed, 4),
            peak_memory_mb=round(peak_ram / (1024 * 1024), 2),
            bytes_written=bytes_written,
            data_files_created=2,
            metadata_files_created=1,
            snapshots_created=1,
            initial_rows=len(baseline),
            final_rows=len(final_records),
            inserted_count=counts.get(ChangeClassification.INSERTED.value, 0),
            updated_count=counts.get(ChangeClassification.UPDATED.value, 0),
            unchanged_count=counts.get(ChangeClassification.UNCHANGED.value, 0),
            unique_canonical_ids=unique_cids,
            duplicates_detected=len(final_records) - unique_cids,
            correctness_passed=(len(final_records) == unique_cids),
            notes="Append phase decoupled from compaction phase."
        )

    # -------------------------------------------------------------------------
    # Comprehensive Benchmark Runner
    # -------------------------------------------------------------------------

    def run_comprehensive_benchmarks(
        self,
        dataset_sizes: Optional[List[int]] = None
    ) -> List[BenchmarkResult]:
        """
        Runs full cross-matrix benchmarking across sizes (500, 5000, 25000)
        and workloads (A, B, C, D).
        """
        sizes = dataset_sizes or [500, 5000, 25000]
        results: List[BenchmarkResult] = []

        for size in sizes:
            baseline = self.generate_synthetic_dataset(count=size)

            # Scenario 1: Workload D (Small batch of 20 records against table)
            batch_d = self.create_benchmark_batch(baseline, batch_size=20, workload="workload_d_small_batch")
            results.append(self.run_strategy_a(baseline, batch_d, "Workload D: 20 records on table"))
            results.append(self.run_strategy_b(baseline, batch_d, "Workload D: 20 records on table"))
            results.append(self.run_strategy_c(baseline, batch_d, "Workload D: 20 records on table"))
            results.append(self.run_strategy_d(baseline, batch_d, "Workload D: 20 records on table"))

            # Scenario 2: Workload C (Mixed: 10% insert, 20% update, 70% unchanged)
            batch_c_size = max(50, int(size * 0.10))
            batch_c = self.create_benchmark_batch(baseline, batch_size=batch_c_size, workload="workload_c_mixed")
            results.append(self.run_strategy_a(baseline, batch_c, f"Workload C: Mixed ({batch_c_size} records)"))
            results.append(self.run_strategy_b(baseline, batch_c, f"Workload C: Mixed ({batch_c_size} records)"))
            results.append(self.run_strategy_c(baseline, batch_c, f"Workload C: Mixed ({batch_c_size} records)"))
            results.append(self.run_strategy_d(baseline, batch_c, f"Workload C: Mixed ({batch_c_size} records)"))

            # Scenario 3: Workload B (100% Unchanged)
            batch_b_size = max(50, int(size * 0.10))
            batch_b = self.create_benchmark_batch(baseline, batch_size=batch_b_size, workload="workload_b_unchanged")
            results.append(self.run_strategy_a(baseline, batch_b, f"Workload B: Unchanged ({batch_b_size} records)"))
            results.append(self.run_strategy_b(baseline, batch_b, f"Workload B: Unchanged ({batch_b_size} records)"))
            results.append(self.run_strategy_c(baseline, batch_b, f"Workload B: Unchanged ({batch_b_size} records)"))
            results.append(self.run_strategy_d(baseline, batch_b, f"Workload B: Unchanged ({batch_b_size} records)"))

        return results

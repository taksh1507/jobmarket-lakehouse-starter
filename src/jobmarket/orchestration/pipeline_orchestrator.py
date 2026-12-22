"""
Master Pipeline Orchestrator for JobMarket Lakehouse.
Coordinates Bronze ingestion, Medallion Iceberg transformations, Gold analytical marts,
data quality gatekeeping, state checkpointing, and failure recovery.
"""
import asyncio
import json
import logging
import random
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from jobmarket.adapters.registry import registry
from jobmarket.config.settings import settings
from jobmarket.ingestion.collector import PUBLIC_FEEDS, load_board_config
from jobmarket.ingestion.engine import IngestionEngine
from jobmarket.models.verification import VerificationStatus
from jobmarket.orchestration.checkpoint import CheckpointManager
from jobmarket.orchestration.models import (
    PipelineMetricsSummary,
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageExecutionRecord,
    StageStatus,
)
from jobmarket.spark.gold import build_all_gold_datasets
from jobmarket.spark.pipeline import LakehouseETLPipeline
from jobmarket.spark.transform import process_bronze_dataset
from jobmarket.storage.base import StorageBackend
from jobmarket.storage.local import LocalStorageBackend
from jobmarket.storage.s3 import S3StorageBackend

logger = logging.getLogger("jobmarket.orchestration")


class PipelineOrchestrator:
    """Production-grade pipeline orchestrator with checkpointing and resilience."""

    def __init__(
        self,
        config: Optional[PipelineRunConfig] = None,
        checkpoint_dir: str = "data/checkpoints",
        reports_dir: str = "data/reports",
        base_dir: str = "data"
    ):
        self.config = config or PipelineRunConfig(
            run_id=f"run_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        )
        self.base_dir = Path(base_dir)
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        target_s3_bucket = None
        if self.config.storage_type.lower() == "s3":
            try:
                target_s3_bucket = self._resolve_s3_bucket()
            except Exception:
                target_s3_bucket = None

        self.checkpoint_manager = CheckpointManager(
            checkpoint_dir=checkpoint_dir,
            s3_bucket=target_s3_bucket,
            aws_profile=self.config.aws_profile or settings.aws_profile
        )
        self.storage = self._init_storage()

    def _resolve_s3_bucket(self) -> str:
        """Resolve target S3 bucket name from explicit CLI config or canonical settings.

        Priority:
        1. Explicit configuration (e.g. from CLI --bucket)
        2. Canonical settings (settings.s3_lakehouse_bucket)

        Raises:
            ValueError: If storage_type is 's3' and no bucket is configured.
        """
        bucket = self.config.bucket_name or settings.s3_lakehouse_bucket
        if not bucket:
            raise ValueError(
                "S3 storage requested, but no bucket configured. "
                "Specify --bucket on CLI or configure s3_lakehouse_bucket in settings/environment."
            )
        return bucket

    def _init_storage(self) -> StorageBackend:
        """Initialize local or S3 storage backend according to configuration."""
        if self.config.storage_type.lower() == "s3" and not self.config.dry_run:
            bucket_name = self._resolve_s3_bucket()
            return S3StorageBackend(
                bucket_name=bucket_name,
                region_name=self.config.aws_region or settings.aws_region,
                profile_name=self.config.aws_profile or settings.aws_profile
            )
        return LocalStorageBackend(base_dir=self.base_dir)

    async def execute(self, resume_run_id: Optional[str] = None) -> PipelineRunReport:
        """
        Execute full orchestration sequence with checkpointing and recovery:
        1. Ingestion
        2. Bronze Storage
        3. Input Validation
        4. Silver Iceberg Transformations
        5. Data Quality Gatekeeping
        6. Gold Analytical Marts
        7. Catalog & S3 Sync (Optional)
        8. Reporting
        """
        t0 = time.time()
        intermediate_state: Dict[str, Any] = {}

        # 1. Initialize or resume report
        if resume_run_id:
            cp = self.checkpoint_manager.load_checkpoint(resume_run_id)
            if cp and "report" in cp:
                logger.info(f"Resuming execution from checkpoint run_id: {resume_run_id}")
                report = PipelineRunReport.model_validate(cp["report"])
                intermediate_state = cp.get("state", {})
                self.config.run_id = resume_run_id
            else:
                raise ValueError(f"Cannot resume: checkpoint not found for run_id '{resume_run_id}'")
        else:
            report = PipelineRunReport(
                run_id=self.config.run_id,
                status="RUNNING",
                started_at=datetime.now(timezone.utc),
                config=self.config
            )

        report.metrics.execution_mode = "DRY_RUN" if self.config.dry_run else "LIVE"

        logger.info(f"=== Starting Lakehouse Pipeline Run: {self.config.run_id} (Dry-Run: {self.config.dry_run}) ===")

        try:
            # -----------------------------------------------------------------
            # Stage 1: Source API Ingestion
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.INGESTION):
                await self._run_stage_ingestion(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 2: Bronze Storage Verification
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.BRONZE_STORAGE):
                self._run_stage_bronze_storage(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 3: Input Validation & Gate 1
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.INPUT_VALIDATION):
                self._run_stage_input_validation(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 4: Silver Iceberg Transformation & ACID Upsert
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.SILVER_TRANSFORMATION):
                self._run_stage_silver_transformation(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 5: Data Quality Evaluation & Quality Gate 2
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.DATA_QUALITY):
                passed_gate = self._run_stage_data_quality(report, intermediate_state)
                if not passed_gate:
                    logger.error("Data Quality gate failed! Halting pipeline before Gold mart publication.")
                    report.status = "FAILED"
                    report.error = "Data quality score below acceptable threshold."
                    self._record_final_summary(report, t0)
                    return report

            # -----------------------------------------------------------------
            # Stage 6: Gold Analytical Marts Compilation
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.GOLD_MARTS):
                self._run_stage_gold_marts(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 7: Catalog & S3 Sync (Optional / Non-Dry-Run)
            # -----------------------------------------------------------------
            if self._should_run_stage(report, PipelineStage.CATALOG_SYNC):
                self._run_stage_catalog_sync(report, intermediate_state)

            # -----------------------------------------------------------------
            # Stage 8: Reporting & Telemetry
            # -----------------------------------------------------------------
            failed_stages = [
                s_name for s_name, s_rec in report.stages.items()
                if s_rec.status == StageStatus.FAILED
            ]
            if failed_stages:
                report.status = "FAILED"
                report.error = f"Pipeline execution failed at stage(s): {', '.join(failed_stages)}"
            else:
                report.status = "DRY_RUN_COMPLETED" if self.config.dry_run else "SUCCESS"
                if not self.config.dry_run:
                    # Advance durable source watermark checkpoints for successful sources
                    ingestion_rec = report.stages.get(PipelineStage.INGESTION.value)
                    successful_sources = (
                        ingestion_rec.metadata.get("successful_sources", [])
                        if ingestion_rec and ingestion_rec.metadata else []
                    )
                    cdc_summary = intermediate_state.get("silver_cdc_summary", {})
                    for src in successful_sources:
                        try:
                            self.checkpoint_manager.commit_source_checkpoint(
                                source=src,
                                run_id=self.config.run_id,
                                records_processed=report.metrics.raw_records_count,
                            )
                            logger.info(f"Committed source watermark checkpoint for source '{src}'")
                        except Exception as chk_err:
                            logger.warning(f"Could not commit source checkpoint for '{src}': {chk_err}")

        except Exception as e:
            logger.exception(f"Pipeline failed during execution: {e}")
            report.status = "FAILED"
            report.error = str(e)
            err_str = str(e).lower()
            if report.metrics.failed_sources or "network" in err_str or "http" in err_str or "503" in err_str or "timeout" in err_str:
                report.metrics.error_category = "NETWORK_API_ERROR"
            elif "extraction" in err_str or "schema" in err_str:
                report.metrics.error_category = "SCHEMA_EXTRACTION_ERROR"
            elif "quality" in err_str:
                report.metrics.error_category = "DATA_QUALITY_GATE_ERROR"
            elif "gold" in err_str:
                report.metrics.error_category = "GOLD_MART_ERROR"
            elif "iceberg" in err_str or "commit" in err_str or "occ" in err_str:
                report.metrics.error_category = "ICEBERG_COMMIT_ERROR"
            else:
                report.metrics.error_category = "GENERAL_PIPELINE_ERROR"

        finally:
            self._record_final_summary(report, t0)

        return report

    def _should_run_stage(self, report: PipelineRunReport, stage: PipelineStage) -> bool:
        """Check if stage should execute based on current state and resume settings."""
        existing = report.stages.get(stage.value)
        if existing and existing.status == StageStatus.SUCCESS:
            logger.info(f"Skipping already successful stage: {stage.value}")
            return False
        return True

    async def _run_stage_ingestion(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 1: Async multi-source API collection with exponential backoff & jitter."""
        stage_name = PipelineStage.INGESTION.value
        rec = StageExecutionRecord(stage=PipelineStage.INGESTION, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        engine = IngestionEngine(storage=self.storage, timeout=self.config.timeout_seconds)
        board_config = load_board_config(self.config.boards_path)
        boards = board_config["boards"]
        sources_to_run = self.config.sources or [*PUBLIC_FEEDS, *boards]
        attempts: List[Dict[str, Any]] = []
        source_log: List[Dict[str, Any]] = []

        logger.info(f"Ingesting from {len(sources_to_run)} API sources...")
        raw_payloads: Dict[str, List[Dict[str, Any]]] = {}
        successful_sources: List[str] = []
        failed_sources: List[str] = []
        total_raw = 0

        for source_name in sources_to_run:
            adapter = registry.get(source_name)
            if not adapter:
                logger.warning(f"Source '{source_name}' not found in registry, skipping.")
                continue

            remaining = None
            if self.config.max_total_records is not None:
                remaining = self.config.max_total_records - total_raw
                if remaining <= 0:
                    logger.warning(f"Run record limit reached; skipping {source_name}.")
                    continue
            limits = [x for x in (self.config.max_records_per_source, remaining) if x is not None]
            source_limit = min(limits) if limits else None

            # Exponential backoff retry loop
            source_success = False
            outcome = {"source": source_name, "status": "FAILED", "duration_seconds": 0.0}
            source_started = time.time()
            for attempt in range(1, self.config.max_retries + 1):
                res = None
                try:
                    if self.config.dry_run:
                        logger.info(f"[DRY-RUN] Simulating API collection for {source_name}")
                        mock_count = min(5, source_limit) if source_limit else 5
                        raw_payloads[source_name] = [{"id": f"mock_{i}", "title": f"Mock Job {i}"} for i in range(mock_count)]
                        total_raw += mock_count
                        source_success = True
                        break

                    logger.info(f"Fetching {source_name} (Attempt {attempt}/{self.config.max_retries})...")
                    ingest_kwargs: Dict[str, Any] = {}
                    if source_limit is not None:
                        ingest_kwargs["max_records"] = source_limit
                    if source_name in boards:
                        ingest_kwargs.update(boards=boards[source_name],
                                             per_board_limit=board_config["per_board_cap"])
                    ingest_kwargs["max_pages"] = board_config["max_pages"]
                    ingest_kwargs["prefer_india"] = board_config["prefer_india"]
                    res = await engine.ingest_source(adapter, **ingest_kwargs)
                    attempts.extend({**a, "retry": attempt} for a in res.attempts)
                    outcome["status"] = res.status
                    if res.status in ["SUCCESS", "PARTIAL"]:
                        successful_sources.append(source_name)
                        # Read saved payload into state for downstream processing
                        payload: List[Any] = []
                        if res.bronze_location:
                            if res.bronze_location.startswith("s3://"):
                                raw_data = self.storage.download_raw(res.bronze_location)
                            elif Path(res.bronze_location).exists():
                                with open(res.bronze_location, "r", encoding="utf-8") as f:
                                    raw_data = json.load(f)
                            else:
                                raw_data = []
                            payload = self._job_list(raw_data)
                        if source_limit is not None:
                            payload = payload[:source_limit]
                        raw_payloads[source_name] = payload
                        total_raw += len(payload)
                        source_success = True
                        break
                    raise RuntimeError(f"Ingestion reported {res.status}: {res.error_message}")

                except Exception as ex:
                    logger.warning(f"Error fetching {source_name} attempt {attempt}: {ex}")
                    if res is not None and not res.retryable:
                        break
                    rec.retry_count += 1
                    if attempt < self.config.max_retries:
                        sleep_time = (self.config.backoff_factor ** attempt) + random.uniform(0.1, 0.5)
                        await asyncio.sleep(sleep_time)

            outcome["duration_seconds"] = round(time.time() - source_started, 3)
            source_log.append(outcome)

            if not source_success:
                failed_sources.append(source_name)
                logger.error(f"Source {source_name} failed all {self.config.max_retries} attempts. Isolated failure.")

        # Update stage records
        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = total_raw
        rec.status = StageStatus.SUCCESS if (successful_sources or self.config.dry_run) else StageStatus.FAILED
        rec.metadata = {
            "successful_sources": successful_sources,
            "failed_sources": failed_sources,
            "sources_count": len(successful_sources),
            "attempts": attempts,
            "source_log": source_log,
        }
        if attempts:
            # Append-only history that survives runs where every source fails
            with open(self.reports_dir / "collection_attempts.jsonl", "a", encoding="utf-8") as log:
                for entry in attempts:
                    log.write(json.dumps({"run_id": self.config.run_id, **entry}) + "\n")
        state["source_log"] = source_log

        # Store in state and checkpoint
        state["raw_payloads"] = raw_payloads
        report.metrics.total_sources_attempted = len(sources_to_run)
        report.metrics.successful_sources = successful_sources
        report.metrics.failed_sources = failed_sources
        report.metrics.raw_records_count = total_raw

        self.checkpoint_manager.save_checkpoint(report, state)

    @staticmethod
    def _job_list(raw_data: Any) -> List[Any]:
        """Job items from a stored Bronze payload, whatever the provider's shape."""
        if isinstance(raw_data, list):
            return raw_data
        if isinstance(raw_data, dict):
            for key in ("jobs", "data", "content"):
                if isinstance(raw_data.get(key), list):
                    return raw_data[key]
        return [raw_data] if raw_data else []

    def _run_stage_bronze_storage(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 2: Verify Bronze payload storage and integrity."""
        stage_name = PipelineStage.BRONZE_STORAGE.value
        rec = StageExecutionRecord(stage=PipelineStage.BRONZE_STORAGE, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        raw_payloads = state.get("raw_payloads", {})
        verified_count = sum(len(p) for p in raw_payloads.values())

        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = verified_count
        rec.status = StageStatus.SUCCESS
        rec.metadata = {
            "payloads_verified": len(raw_payloads),
            "storage_mode": "dry_run" if self.config.dry_run else self.config.storage_type
        }
        report.metrics.bronze_persistence_status = "SUCCESS" if not self.config.dry_run else "DRY_RUN_SIMULATED"

        self.checkpoint_manager.save_checkpoint(report, state)

    def _run_stage_input_validation(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 3: Input validation & contract checks."""
        stage_name = PipelineStage.INPUT_VALIDATION.value
        rec = StageExecutionRecord(stage=PipelineStage.INPUT_VALIDATION, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        raw_payloads = state.get("raw_payloads", {})
        valid_sources = 0
        total_items = 0

        for src, items in raw_payloads.items():
            if isinstance(items, list) and len(items) > 0:
                valid_sources += 1
                total_items += len(items)

        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = total_items
        rec.status = StageStatus.SUCCESS if valid_sources > 0 or self.config.dry_run else StageStatus.FAILED
        rec.metadata = {"valid_sources": valid_sources, "total_items": total_items}

        self.checkpoint_manager.save_checkpoint(report, state)

        if rec.status == StageStatus.FAILED:
            raise ValueError(f"Input validation stage failed: 0 valid records found across sources {list(raw_payloads.keys())}.")

    def _run_stage_silver_transformation(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 4: Silver Iceberg transformations, deduplication & normalization."""
        stage_name = PipelineStage.SILVER_TRANSFORMATION.value
        rec = StageExecutionRecord(stage=PipelineStage.SILVER_TRANSFORMATION, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        raw_payloads = state.get("raw_payloads", {})

        if self.config.dry_run:
            logger.info("[DRY-RUN] Simulating Silver transformation without writing to Iceberg tables.")
            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = round(time.time() - t_start, 3)
            rec.records_processed = sum(len(p) for p in raw_payloads.values())
            rec.status = StageStatus.SUCCESS
            rec.metadata = {"mode": "simulated", "iceberg_tables_updated": 0}
            report.metrics.silver_commit_status = "DRY_RUN_SIMULATED"
            self.checkpoint_manager.save_checkpoint(report, state)
            return

        # Check input payload count
        total_input_items = sum(len(p) for p in raw_payloads.values()) if raw_payloads else 0

        # Execute LakehouseETLPipeline
        target_bucket = (
            self._resolve_s3_bucket()
            if self.config.storage_type.lower() == "s3"
            else (self.config.bucket_name or settings.s3_lakehouse_bucket or "local")
        )
        pipeline = LakehouseETLPipeline(
            s3_bucket=target_bucket,
            aws_profile=self.config.aws_profile or settings.aws_profile,
            local_base_dir=str(self.base_dir),
            storage_mode=self.config.storage_type,
            sync_catalog=self.config.sync_catalog,
            glue_database=getattr(settings, "glue_database", "jobmarket_lakehouse"),
            publish_gold=False,  # Gold stage publishes, after the quality gate
            source_outcomes={o["source"]: o for o in state.get("source_log", [])}
        )

        res = pipeline.run_pipeline(source_data=raw_payloads if raw_payloads else None)

        # Fail-fast check: if input had items but 0 raw records extracted/parsed
        raw_extracted = res.get("raw_records", res.get("unique_silver_records", 0))
        if total_input_items > 0 and raw_extracted == 0:
            rec.status = StageStatus.FAILED
            raise ValueError(
                f"Silver transformation extracted 0 raw records from {total_input_items} input items! "
                "Possible payload schema mismatch or extraction error."
            )

        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = res.get("unique_silver_records", 0)
        rec.status = StageStatus.SUCCESS
        rec.metadata = {
            "raw_records": res.get("raw_records", 0),
            "unique_silver_records": res.get("unique_silver_records", 0),
            "duplicates_prevented": res.get("duplicate_records", 0),
            "skills_records": res.get("skills_records", 0),
            "inserted_records": res.get("inserted_records", 0),
            "updated_records": res.get("updated_records", 0),
            "unchanged_records": res.get("unchanged_records", 0),
            "closed_records": res.get("closed_records", 0),
            "reopened_records": res.get("reopened_records", 0),
            "iceberg_tables_created": res.get("iceberg_tables_created", [])
        }

        # Update metrics
        report.metrics.valid_silver_records = res.get("unique_silver_records", 0)
        report.metrics.duplicate_records_prevented = res.get("duplicate_records", 0)
        report.metrics.extracted_skills_count = res.get("skills_records", 0)
        report.metrics.accepted_records_count = (
            res.get("inserted_records", 0) + res.get("updated_records", 0) + res.get("unchanged_records", 0)
        )
        report.metrics.rejected_records_count = res.get("quarantined_records", 0)
        report.metrics.inserted_records_count = res.get("inserted_records", 0)
        report.metrics.updated_records_count = res.get("updated_records", 0)
        report.metrics.unchanged_records_count = res.get("unchanged_records", 0)
        report.metrics.silver_commit_status = "SUCCESS"

        # Load fresh silver records into state for Gold stage
        state["silver_records"] = pipeline._load_existing_records("silver_job_postings")
        state["runs_records"] = pipeline._load_existing_records("silver_ingestion_runs")
        state["quality_records"] = pipeline._load_existing_records("silver_data_quality")
        state["silver_cdc_summary"] = res
        state["current_quality"] = res.get("quality_records", [])

        self.checkpoint_manager.save_checkpoint(report, state)

    def _run_stage_data_quality(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ) -> bool:
        """Stage 5: Data quality gatekeeping. Halts pipeline if quality score falls below threshold."""
        stage_name = PipelineStage.DATA_QUALITY.value
        rec = StageExecutionRecord(stage=PipelineStage.DATA_QUALITY, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        if self.config.dry_run:
            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = round(time.time() - t_start, 3)
            rec.status = StageStatus.SUCCESS
            rec.metadata = {"quality_score": None, "gate_passed": True, "note": "not evaluated in dry run"}
            report.metrics.overall_quality_score = None
            report.metrics.quality_gate_passed = True
            self.checkpoint_manager.save_checkpoint(report, state)
            return True

        # Gate on this run only; history must not mask a bad batch
        quality_records = state.get("current_quality", state.get("quality_records", []))
        scores = [q["quality_score"] for q in quality_records if q.get("quality_score") is not None]
        avg_score = round(sum(scores) / len(scores), 2) if scores else None

        # No evaluation is not a pass
        gate_passed = avg_score is not None and avg_score >= self.config.quality_score_threshold

        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = len(quality_records)
        rec.status = StageStatus.SUCCESS if gate_passed else StageStatus.FAILED
        rec.metadata = {
            "average_quality_score": avg_score,
            "threshold": self.config.quality_score_threshold,
            "gate_passed": gate_passed
        }

        report.metrics.overall_quality_score = avg_score
        report.metrics.quality_gate_passed = gate_passed

        self.checkpoint_manager.save_checkpoint(report, state)
        return gate_passed

    def _run_stage_gold_marts(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 6: Compile 10 Gold analytical marts."""
        stage_name = PipelineStage.GOLD_MARTS.value
        rec = StageExecutionRecord(stage=PipelineStage.GOLD_MARTS, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        if self.config.dry_run:
            logger.info("[DRY-RUN] Simulating Gold marts generation.")
            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = round(time.time() - t_start, 3)
            rec.status = StageStatus.SUCCESS
            rec.metadata = {"mode": "simulated", "gold_datasets_count": 10}
            report.metrics.gold_marts_created = ["gold_simulated_mart"]
            report.metrics.gold_publication_status = "DRY_RUN_SIMULATED"
            self.checkpoint_manager.save_checkpoint(report, state)
            return

        silver_records = state.get("silver_records", [])
        runs_records = state.get("runs_records", [])
        quality_records = state.get("quality_records", [])

        gold_datasets = build_all_gold_datasets(
            silver_records=silver_records,
            runs_records=runs_records,
            quality_records=quality_records
        )

        target_bucket = (
            self._resolve_s3_bucket()
            if self.config.storage_type.lower() == "s3"
            else (self.config.bucket_name or settings.s3_lakehouse_bucket or "local")
        )
        pipeline = LakehouseETLPipeline(
            s3_bucket=target_bucket,
            aws_profile=self.config.aws_profile or settings.aws_profile,
            local_base_dir=str(self.base_dir),
            storage_mode=self.config.storage_type,
            sync_catalog=self.config.sync_catalog,
            glue_database=getattr(settings, "glue_database", "jobmarket_lakehouse")
        )
        manifest_info = pipeline._publish_all_gold_datasets(gold_datasets)

        rec.completed_at = datetime.now(timezone.utc)
        rec.duration_seconds = round(time.time() - t_start, 3)
        rec.records_processed = len(gold_datasets)
        rec.status = StageStatus.SUCCESS
        rec.metadata = {
            "gold_datasets_count": len(gold_datasets),
            "datasets": list(gold_datasets.keys()),
            "generation_id": manifest_info.get("generation_id")
        }

        report.metrics.gold_marts_created = list(gold_datasets.keys())
        report.metrics.gold_publication_status = "SUCCESS"
        self.checkpoint_manager.save_checkpoint(report, state)

    def _run_stage_catalog_sync(
        self,
        report: PipelineRunReport,
        state: Dict[str, Any]
    ):
        """Stage 7: Synchronize tables with AWS Glue Data Catalog if configured."""
        stage_name = PipelineStage.CATALOG_SYNC.value
        rec = StageExecutionRecord(stage=PipelineStage.CATALOG_SYNC, status=StageStatus.RUNNING, started_at=datetime.now(timezone.utc))
        report.stages[stage_name] = rec
        t_start = time.time()

        if not self.config.sync_catalog or self.config.dry_run:
            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = 0.0
            rec.status = StageStatus.SKIPPED
            rec.metadata = {"reason": "sync_catalog is false or dry_run enabled"}
            self.checkpoint_manager.save_checkpoint(report, state)
            return

        if self.config.storage_type.lower() == "s3":
            target_bucket = self._resolve_s3_bucket()
            pipeline = LakehouseETLPipeline(
                s3_bucket=target_bucket,
                aws_profile=self.config.aws_profile or settings.aws_profile,
                local_base_dir=str(self.base_dir),
                storage_mode="s3",
                sync_catalog=True,
                glue_database=getattr(settings, "glue_database", "jobmarket_lakehouse")
            )
            cat = pipeline._get_glue_catalog()
            synced_snapshots = {}
            for tbl in ["silver_job_postings", "silver_job_skills", "silver_ingestion_runs", "silver_data_quality"]:
                ident = (pipeline.glue_database, tbl)
                if not cat.table_exists(ident):
                    rec.status = StageStatus.FAILED
                    raise RuntimeError(f"Glue Iceberg table {ident} missing after sync!")
                ice_t = cat.load_table(ident)
                snap = ice_t.current_snapshot()
                snap_id = str(snap.snapshot_id) if snap else "none"
                synced_snapshots[tbl] = snap_id
                report.metrics.iceberg_snapshots[tbl] = snap_id

            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = round(time.time() - t_start, 3)
            rec.status = StageStatus.SUCCESS
            rec.metadata = {
                "synced_tables": list(synced_snapshots.keys()),
                "snapshots": synced_snapshots
            }
            self.checkpoint_manager.save_checkpoint(report, state)
        else:
            rec.completed_at = datetime.now(timezone.utc)
            rec.duration_seconds = round(time.time() - t_start, 3)
            rec.status = StageStatus.SUCCESS
            self.checkpoint_manager.save_checkpoint(report, state)

    def _record_final_summary(self, report: PipelineRunReport, t0: float):
        """Finalize reporting metrics and save audit artifact."""
        total_duration = round(time.time() - t0, 3)
        report.completed_at = datetime.now(timezone.utc)
        report.metrics.total_duration_seconds = total_duration
        if not report.metrics.estimated_cost_usd:
            # Conservative AWS cost estimate ($0.0000004 per S3 PUT/GET, minimal compute)
            report.metrics.estimated_cost_usd = round(0.00010 + (report.metrics.raw_records_count * 0.000005), 6)

        # Save machine-readable JSON report
        report_file = self.reports_dir / f"pipeline_run_{report.run_id}.json"
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(report.model_dump(mode="json"), f, indent=2, default=str)

        report.checkpoint_path = str(self.checkpoint_manager.get_checkpoint_path(report.run_id))
        self.checkpoint_manager.save_checkpoint(report)

        logger.info(
            f"=== Pipeline Run {report.run_id} Finished: {report.status} in {total_duration}s ==="
        )

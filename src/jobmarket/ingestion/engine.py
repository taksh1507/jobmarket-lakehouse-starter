"""Async Ingestion Engine with failure isolation, retries, and multi-tier persistence."""
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field

from jobmarket.adapters.base import BaseAdapter
from jobmarket.adapters.registry import registry
from jobmarket.config.settings import settings
from jobmarket.normalization.geo import is_india_job
from jobmarket.ingestion.collector import DEFAULT_MAX_PAGES, bounded_payload, fetch_board
from jobmarket.models.verification import RawPayload, VerificationResult, VerificationStatus
from jobmarket.monitoring.logger import get_logger, mask_secrets
from jobmarket.quality.validator import DataQualityValidator
from jobmarket.storage.base import StorageBackend
from jobmarket.storage.local import LocalStorageBackend

logger = get_logger("jobmarket.ingestion")


class IngestionResult(BaseModel):
    """Result of an ingestion run for a single source."""
    source: str
    run_id: str
    status: str  # "SUCCESS", "FAILED", "PARTIAL"
    http_status: Optional[int] = None
    record_count: int = 0
    bronze_location: Optional[str] = None
    silver_location: Optional[str] = None
    duration_seconds: float = 0.0
    quality_score: Optional[float] = None
    quality_pass_rate: Optional[float] = None
    error_message: Optional[str] = None
    attempts: List[Dict[str, Any]] = Field(default_factory=list)
    retryable: bool = True
    executed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IngestionEngine:
    """Async engine managing multi-source API verification, raw fetching, and persistence."""

    def __init__(
        self,
        storage: Optional[StorageBackend] = None,
        timeout: float = 20.0,
        concurrency: int = 5,
        max_retries: int = 3,
    ):
        self.storage = storage or LocalStorageBackend()
        self.timeout = timeout
        self.semaphore = asyncio.Semaphore(concurrency)
        self.max_retries = max_retries
        self.quality_validator = DataQualityValidator()

    async def verify_source(
        self,
        adapter: BaseAdapter,
        board_slug: Optional[str] = None,
        save_raw: bool = True
    ) -> VerificationResult:
        """
        Verify an individual source adapter with failure isolation,
        timeout, retries on transient errors, and raw payload persistence.
        """
        async with self.semaphore:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                headers={"User-Agent": "JobMarketLakehouse/1.0 (Educational API validation)"}
            ) as client:
                t0 = time.time()
                result = await adapter.verify(client, board_slug=board_slug)
                duration = time.time() - t0

                # If working and save_raw is True, fetch and save the bronze raw payload
                if result.status == VerificationStatus.WORKING and save_raw:
                    try:
                        raw_payload = await adapter.fetch_raw(client, board_slug=board_slug)
                        saved_path = self.storage.save_raw(
                            raw_payload,
                            record_count=result.job_count,
                            duration_seconds=duration
                        )
                        logger.info(f"[{adapter.name}] Saved bronze raw response to {saved_path}")
                    except Exception as err:
                        logger.warning(f"[{adapter.name}] Failed to save raw bronze response: {err}")

                return result

    async def verify_all(
        self,
        boards: Optional[Dict[str, str]] = None,
        save_raw: bool = True
    ) -> List[VerificationResult]:
        """Verify all 18 registered adapters concurrently with source-level failure isolation."""
        boards = boards or {}
        adapters = registry.list_all()
        tasks = []

        for adapter in adapters:
            board_slug = boards.get(adapter.name)
            if not board_slug and adapter.meta.default_sample_slug:
                board_slug = adapter.meta.default_sample_slug

            tasks.append(self.verify_source(adapter, board_slug=board_slug, save_raw=save_raw))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        final_results: List[VerificationResult] = []
        for adapter, res in zip(adapters, results):
            if isinstance(res, Exception):
                logger.error(f"[{adapter.name}] Unhandled exception during check: {res}")
                final_results.append(VerificationResult(
                    source=adapter.name,
                    status=VerificationStatus.FAILED,
                    error_message=str(res)
                ))
            else:
                final_results.append(res)

        return final_results

    async def ingest_source(
        self,
        adapter: BaseAdapter,
        board_slug: Optional[str] = None,
        max_records: Optional[int] = None,
        boards: Optional[Dict[str, str]] = None,
        per_board_limit: Optional[int] = None,
        max_pages: int = DEFAULT_MAX_PAGES,
        prefer_india: bool = False,
    ) -> IngestionResult:
        """
        Collect one provider (a public feed, one board, or many company boards),
        bounded before persistence, then write Bronze and Silver.

        `boards` maps board slug to employer name. `max_records` caps the whole
        provider and `per_board_limit` caps each board.
        """
        async with self.semaphore:
            t0 = time.time()
            if not boards:
                pre_check = adapter.check_prerequisites(board_slug)
                if pre_check is not None:
                    reason = pre_check.notes or f"Prerequisite check failed: {pre_check.status.value}"
                    return IngestionResult(
                        source=adapter.name, run_id="none", status="BLOCKED", error_message=reason,
                        retryable=False,
                        attempts=[{"source": adapter.name, "board": board_slug,
                                   "status": "CONFIG_REQUIRED", "error": reason,
                                   "attempted_at": datetime.now(timezone.utc).isoformat()}],
                    )

            targets = list(boards.items()) if boards else [(board_slug, None)]
            attempts: List[Dict[str, Any]] = []
            raw_jobs: List[Dict[str, Any]] = []
            first_payload: Optional[RawPayload] = None

            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout,
                    follow_redirects=True,
                    headers={"User-Agent": "JobMarketLakehouse/1.0 (Live Ingestion)"}
                ) as client:
                    for slug, company in targets:
                        remaining = None if max_records is None else max_records - len(raw_jobs)
                        if remaining is not None and remaining <= 0:
                            break
                        limits = [x for x in (remaining, per_board_limit) if x is not None]
                        jobs, attempt, payload = await fetch_board(
                            adapter, client, board=slug,
                            limit=min(limits) if limits else None, max_pages=max_pages,
                            prefer=is_india_job if prefer_india else None)
                        attempts.append(attempt)
                        if jobs and company:
                            jobs = [{**job, "company_name": company} for job in jobs]
                        raw_jobs.extend(jobs)
                        first_payload = first_payload or payload

                failures = [a for a in attempts if a["status"] not in ("FETCHED", "EMPTY")]
                errors = "; ".join(f"{a['board'] or a['source']}: {a['error']}" for a in failures)[:600]

                if not raw_jobs:
                    return IngestionResult(
                        source=adapter.name,
                        run_id=first_payload.run_id if first_payload else "failed",
                        status="FAILED" if failures else "EMPTY",
                        http_status=attempts[-1].get("http_status") if attempts else None,
                        duration_seconds=round(time.time() - t0, 3),
                        error_message=errors or "Reachable endpoint returned 0 job postings",
                        attempts=attempts,
                        retryable=any(a["retryable"] for a in failures),
                    )

                data = {"jobs": raw_jobs} if boards else bounded_payload(first_payload.data, raw_jobs)
                raw_payload = first_payload.model_copy(update={"data": data})
                record_count = len(raw_jobs)
                bronze_uri = self.storage.save_raw(
                    raw_payload, record_count=record_count, duration_seconds=time.time() - t0)

                silver_records = []
                for item in raw_jobs:
                    try:
                        named = item.get("company_name")
                        silver_records.append(adapter.normalize_job(
                            item, company_name=named if isinstance(named, str) else board_slug or adapter.name))
                    except Exception as norm_err:
                        logger.warning(f"[{adapter.name}] Normalization error on record: {norm_err}")

                dq_report = self.quality_validator.validate_dataset(
                    silver_records, run_id=raw_payload.run_id, source=adapter.name)
                silver_uri = self.storage.save_silver(
                    silver_records, source=adapter.name, run_id=raw_payload.run_id)

                return IngestionResult(
                    source=adapter.name,
                    run_id=raw_payload.run_id,
                    status="PARTIAL" if failures else "SUCCESS",
                    http_status=raw_payload.http_status,
                    record_count=len(silver_records),
                    bronze_location=bronze_uri,
                    silver_location=silver_uri,
                    duration_seconds=round(time.time() - t0, 3),
                    quality_score=dq_report.quality_score,
                    quality_pass_rate=dq_report.pass_rate,
                    error_message=errors or None,
                    attempts=attempts,
                )

            except Exception as exc:
                logger.error(f"[{adapter.name}] Ingestion failed: {mask_secrets(str(exc))}")
                return IngestionResult(
                    source=adapter.name,
                    run_id="failed",
                    status="FAILED",
                    duration_seconds=round(time.time() - t0, 3),
                    error_message=mask_secrets(str(exc)),
                    attempts=attempts,
                )

    async def ingest_all_working(
        self,
        boards: Optional[Dict[str, str]] = None
    ) -> List[IngestionResult]:
        """Verify all sources first, then ingest only those that are confirmed WORKING."""
        boards = boards or {}
        # First verify to identify working sources
        verification_results = await self.verify_all(boards=boards, save_raw=False)
        working_sources = {
            r.source: r for r in verification_results if r.status == VerificationStatus.WORKING
        }

        logger.info(f"Identified {len(working_sources)} WORKING sources for live ingestion: {list(working_sources.keys())}")

        tasks = []
        for src_name, ver_res in working_sources.items():
            adapter = registry.get(src_name)
            if adapter:
                board_slug = boards.get(src_name) or ver_res.board_slug or adapter.meta.default_sample_slug
                tasks.append(self.ingest_source(adapter, board_slug=board_slug))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        final_ingestion: List[IngestionResult] = []
        for src_name, res in zip(working_sources.keys(), results):
            if isinstance(res, Exception):
                final_ingestion.append(IngestionResult(
                    source=src_name,
                    run_id="error",
                    status="FAILED",
                    error_message=str(res)
                ))
            else:
                final_ingestion.append(res)

        return final_ingestion

    def generate_reports(self, results: List[VerificationResult]) -> Dict[str, str]:
        """Generate both JSON and Markdown verification reports and persist them."""
        # 1. JSON Report
        json_data = [res.to_dict() for res in results]
        json_str = json.dumps(json_data, indent=2, ensure_ascii=False)
        json_path = self.storage.save_report("api_verification.json", json_str)

        # 2. Markdown Report
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        summary_counts: Dict[str, int] = {}
        for r in results:
            summary_counts[r.status.value] = summary_counts.get(r.status.value, 0) + 1

        md_lines = [
            "# JobMarket Lakehouse — API Source Verification Report",
            "",
            f"**Generated:** {now_str}  ",
            f"**Total Target Sources Evaluated:** {len(results)}  ",
            "",
            "## Executive Summary",
            "",
            "| Verification Status | Provider Count | Description |",
            "| :--- | :--- | :--- |",
            f"| `WORKING` | {summary_counts.get('WORKING', 0)} | Live endpoints verified with usable job postings |",
            f"| `EMPTY` | {summary_counts.get('EMPTY', 0)} | Reachable endpoints returning 0 active postings |",
            f"| `CONFIG_REQUIRED` | {summary_counts.get('CONFIG_REQUIRED', 0)} | Requires employer board slug or tenant ID |",
            f"| `AUTH_REQUIRED` | {summary_counts.get('AUTH_REQUIRED', 0)} | Requires registered API key or token credentials |",
            f"| `RESTRICTED` | {summary_counts.get('RESTRICTED', 0)} | Access restricted or protected |",
            f"| `RATE_LIMITED` | {summary_counts.get('RATE_LIMITED', 0)} | Provider rate limit exceeded |",
            f"| `FAILED` | {summary_counts.get('FAILED', 0)} | HTTP errors or network failures |",
            "",
            "## Provider Detailed Status",
            "",
            "| Provider | Status | HTTP Status | Job Count | Board / Tenant | Notes & Details |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]

        for r in results:
            http_st = str(r.http_status) if r.http_status is not None else "-"
            cnt = str(r.job_count) if r.job_count is not None else "-"
            board = r.board_slug or "-"
            detail = r.error_message or r.notes or "-"
            detail_clean = detail.replace("|", "\\|").replace("\n", " ")
            md_lines.append(f"| **{r.source}** | `{r.status.value}` | {http_st} | {cnt} | `{board}` | {detail_clean} |")

        md_lines.extend([
            "",
            "## Architecture Note",
            "",
            "- **Honest Classification**: No mock or synthetic successful data is reported as `WORKING`.",
            "- **Failure Isolation**: Each source runs independently with asynchronous timeouts.",
            "- **Local Bronze Persistence**: Verified payloads are archived in `data/raw/` for downstream Lakehouse transformation.",
            "",
        ])

        md_str = "\n".join(md_lines)
        md_path = self.storage.save_report("api_verification.md", md_str)

        return {"json": json_path, "markdown": md_path}

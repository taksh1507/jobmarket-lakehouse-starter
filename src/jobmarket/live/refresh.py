"""Fetch real public API responses, run the existing lakehouse pipeline and promote.

No demo fixture import, AWS operation or publication happens in this module.
A failed source or quality check leaves the last good generation untouched.
"""
import argparse
import asyncio
from datetime import datetime, timezone, timedelta
import hashlib
import json
import logging
import os
from pathlib import Path
import signal
import time
import uuid

import httpx
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from dashboard.data.loader import load_from_parquet_dir
from dashboard.data.validator import GOLD_SCHEMAS, validate_gold_bundle
from jobmarket.adapters.registry import registry
from jobmarket.ingestion.collector import fetch_board, next_page_url
from jobmarket.normalization.geo import country_counts, india_summary, is_india_job
from jobmarket.spark.pipeline import LakehouseETLPipeline

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = ROOT / ".cache" / "jobmarket"
PUBLIC_SOURCES = ("arbeitnow", "remotive", "himalayas")
REQUIRED_SOURCES = ("arbeitnow", "remotive")  # must succeed; other feeds and boards are best-effort
BOARDS_FILE = ROOT / "configs" / "live_boards.json"


def load_boards(path: Path = BOARDS_FILE) -> dict:
    """Company boards for Greenhouse/Lever: {"per_board_cap": n, "greenhouse": {slug: name}, "lever": {...}}."""
    return read_json(path)
logger = logging.getLogger("jobmarket.live")


def now():
    return datetime.now(timezone.utc).isoformat()


RUN_HISTORY_LIMIT = 5000


def attempt_rows(details: list, run_id: str, at: str) -> list:
    """One reliability row per feed or board attempted, so failures stay visible."""
    rejected = {d["source"] for d in details if d["status"] == "EXCLUDED_QUALITY"}
    rows = []
    for index, detail in enumerate(d for d in details if d["status"] != "EXCLUDED_QUALITY"):
        provider = detail["source"].split(":")[0]
        # A board that answers with no openings was still collected successfully
        answered = detail["status"] == "FETCHED" or detail.get("http_status") == 200 and ":" in detail["source"]
        outcome = "EXCLUDED_QUALITY" if provider in rejected else "SUCCESS" if answered else "FAILED"
        rows.append({"run_id": f"{run_id}_{index}", "source": provider, "collection_timestamp": at,
                     "raw_records": detail.get("provider_records") or 0,
                     "valid_records": 0 if provider in rejected else detail.get("processed_records") or 0,
                     "processing_duration_seconds": detail.get("duration_seconds") or 0.0,
                     "status": outcome})
    return rows


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    with temporary.open("w") as stream:
        json.dump(value, stream, indent=2, default=str)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


class LiveRefresh:
    def __init__(self, cache: Path = DEFAULT_CACHE, interval: int = 21600,
                 max_records: int = 1000, client: httpx.AsyncClient | None = None,
                 sources: tuple = PUBLIC_SOURCES, boards: dict | None = None):
        self.sources = tuple(sources)
        self.boards = load_boards() if boards is None else boards
        self.cache = Path(cache).resolve()
        self.interval = interval
        self.max_records = max_records
        self.client = client
        self.state_path = self.cache / "live_status.json"

    async def _fetch_boards(self, client, status, payloads, generation):
        """Fetch configured company boards per ATS; one broken board never blocks the rest."""
        cap = int(self.boards.get("per_board_cap", 40))
        for ats in ("greenhouse", "lever"):
            boards = self.boards.get(ats) or {}
            if not boards:
                continue
            adapter = registry.get(ats)
            collected, fetched_at = [], None
            for slug, company in boards.items():
                jobs, attempt, raw = await fetch_board(
                    adapter, client, board=slug,
                    prefer=is_india_job if self.boards.get("prefer_india") else None)
                detail = {"source": f"{ats}:{slug}", "endpoint": adapter.build_url(slug), "status": "FAILED",
                          "fetched_at": None, "http_status": attempt["http_status"], "provider_records": len(jobs),
                          "processed_records": 0, "sha256": None, "error": None,
                          "duration_seconds": attempt["duration_seconds"]}
                if jobs:
                    bounded = [{**job, "company_name": company} for job in jobs[:cap]]
                    collected.extend(bounded)
                    fetched_at = raw.collected_at.isoformat()
                    detail.update(status="FETCHED", fetched_at=fetched_at, processed_records=len(bounded),
                                  sha256=hashlib.sha256(json.dumps(raw.data, sort_keys=True, default=str).encode()).hexdigest(),
                                  truncated=len(jobs) > len(bounded))
                elif attempt["status"] == "EMPTY":
                    detail["error"] = "Board returned no jobs."
                elif attempt["http_status"] and attempt["http_status"] >= 400:
                    detail["error"] = f"Board returned HTTP {attempt['http_status']}."
                else:
                    detail["error"] = "Board connection failed or timed out."
                status["sources"].append(detail)
            if collected:
                payloads[ats] = [{"data": collected, "collection_timestamp": fetched_at}]

    @staticmethod
    def _exclude_low_quality_optional(status, payloads):
        """Drop best-effort feeds that would fail the existing quality gate; core feeds stay gated."""
        from jobmarket.spark.transform import process_bronze_dataset
        for name in [n for n in payloads if n not in REQUIRED_SOURCES]:
            result = process_bronze_dataset(payloads[name], source=name, run_id="preflight")
            metrics = result["metrics"]
            if result["valid_records_count"] == 0 or not metrics["pass_threshold"]:
                payloads.pop(name)
                status["sources"].append({
                    "source": name, "endpoint": None, "status": "EXCLUDED_QUALITY", "http_status": None,
                    "fetched_at": None, "provider_records": result["raw_records_count"],
                    "processed_records": result["valid_records_count"], "sha256": None,
                    "error": f"Excluded: quality {metrics['quality_score']}% (missing skills {metrics['missing_skills_pct']}%, "
                             f"{result['quarantined_records_count']} quarantined).",
                })

    async def refresh(self):
        started = now()
        generation = f"gold_live_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:8]}"
        previous = read_json(self.state_path)
        history_path = self.cache / "run_history.json"
        history = read_json(history_path) or []
        status = {"enabled": True, "state": "FETCHING", "last_attempt_at": started,
                  "last_success_at": previous.get("last_success_at"),
                  "generation_id": previous.get("generation_id"), "interval_seconds": self.interval,
                  "next_attempt_at": None, "sources": [], "message": "Fetching public job APIs.",
                  "records": previous.get("records"), "coverage": "Bounded API responses; not the entire job market."}
        atomic_json(self.state_path, status)
        payloads = {}
        owned_client = self.client is None
        client = self.client or httpx.AsyncClient(timeout=30, follow_redirects=True)
        try:
            for source in self.sources:
                adapter = registry.get(source)
                tick = time.monotonic()
                detail = {"source": source, "endpoint": adapter.build_url(), "status": "FAILED",
                          "fetched_at": None, "http_status": None, "provider_records": 0,
                          "processed_records": 0, "sha256": None, "error": None}
                try:
                    raw = await adapter.fetch_raw(client)
                    jobs = adapter.parse_jobs(raw.data)
                    if not jobs:
                        raise ValueError("No usable job records returned; keeping the previous generation.")
                    # Archive the actual provider response before applying our explicit processing cap.
                    content = json.dumps(raw.data, ensure_ascii=False, sort_keys=True).encode()
                    digest = hashlib.sha256(content).hexdigest()
                    archive = self.cache / "bronze" / source / generation
                    archive.mkdir(parents=True, exist_ok=False)
                    (archive / "payload.json").write_bytes(content)
                    atomic_json(archive / "manifest.json", {"source": source, "url": raw.request_url,
                                "collected_at": raw.collected_at.isoformat(), "http_status": raw.http_status,
                                "sha256": digest, "provider_records": len(jobs)})
                    # Himalayas pages are small, so read a few more
                    data, pages = raw.data, 1
                    while source == "himalayas" and pages < 5:
                        url = next_page_url(source, raw.request_url, data, pages, len(jobs))
                        if not url:
                            break
                        response = await client.get(url, headers=adapter.get_headers())
                        if response.status_code != 200:
                            break
                        data = response.json()
                        page_jobs = adapter.parse_jobs(data)
                        if not page_jobs:
                            break
                        jobs, pages = jobs + page_jobs, pages + 1
                    bounded = jobs[:self.max_records]
                    body = {"data" if source == "arbeitnow" else "jobs": bounded}
                    payloads[source] = [{"data": body, "collection_timestamp": raw.collected_at.isoformat()}]
                    detail.update(status="FETCHED", fetched_at=raw.collected_at.isoformat(),
                                  http_status=raw.http_status, provider_records=len(jobs),
                                  processed_records=len(bounded), sha256=digest,
                                  truncated=len(jobs) > len(bounded),
                                  additional_pages=bool(isinstance(raw.data, dict) and (raw.data.get("links") or {}).get("next")))
                except httpx.ProxyError:
                    detail["error"] = "NETWORK_POLICY: proxy blocked access to this public provider."
                except httpx.HTTPStatusError as error:
                    detail["http_status"] = error.response.status_code
                    detail["error"] = f"Provider returned HTTP {error.response.status_code}."
                except httpx.RequestError:
                    detail["error"] = "Provider connection failed or timed out."
                except ValueError as error:
                    detail["error"] = str(error)
                detail["duration_seconds"] = round(time.monotonic() - tick, 3)
                status["sources"].append(detail)
            await self._fetch_boards(client, status, payloads, generation)
            if any(name in self.sources and name not in payloads for name in REQUIRED_SOURCES):
                raise RuntimeError("One or more core public feeds are unavailable. No new generation was published.")
            if not payloads:
                raise RuntimeError("No public feed or company board was reachable. No new generation was published.")
            self._exclude_low_quality_optional(status, payloads)
            failed = [d["source"] for d in status["sources"] if d["status"] != "FETCHED"]
            if failed:
                logger.warning("Publishing without unavailable feeds: %s", ", ".join(failed))
            status.update(state="VALIDATING", message="Building and validating real Bronze/Silver/Gold datasets.")
            atomic_json(self.state_path, status)
            staging = self.cache / "generations" / generation
            pipeline = LakehouseETLPipeline(s3_bucket=None, aws_profile=None,
                         local_base_dir=str(staging), storage_mode="local", sync_catalog=False,
                         run_history=history + attempt_rows(status["sources"], generation, started))
            summary = pipeline.run_pipeline(source_data=payloads)
            if summary["unique_silver_records"] < 1:
                raise ValueError("No valid Silver records; publication rejected.")
            # The legacy writer emits a placeholder column for empty marts.
            # Preserve genuine empty datasets using their existing declared contracts.
            for name, schema in GOLD_SCHEMAS.items():
                parquet = staging / "gold" / f"{name}.parquet"
                if pq.read_metadata(parquet).num_rows == 0:
                    pq.write_table(pa.Table.from_pandas(pd.DataFrame(columns=schema["required_columns"]),
                                                       preserve_index=False), parquet, compression="zstd")
            datasets, manifest = load_from_parquet_dir(staging / "gold")
            postings = pipeline._load_existing_records("silver_job_postings")
            manifest["india"] = india_summary(postings)
            manifest["countries"] = country_counts(postings)
            if any(not bool(item) for item in datasets["gold_data_quality_trends"].pass_threshold.tolist()):
                raise ValueError("A source failed the existing data quality gate; publication rejected.")
            manifest.update(generation_id=generation, expected_silver_postings=summary["unique_silver_records"],
                            mode="live_public", provenance=status["sources"],
                            coverage=status["coverage"], processing_cap_per_source=self.max_records,
                            records_validated=summary["unique_silver_records"])
            report = validate_gold_bundle(datasets, manifest, summary["unique_silver_records"])
            if not report.is_valid:
                raise ValueError("Gold contract validation failed: " + "; ".join(report.errors[:3]))
            # Persist hashes of promoted Parquet artifacts for provenance checks.
            manifest["artifact_sha256"] = {name: hashlib.sha256((staging/"gold"/f"{name}.parquet").read_bytes()).hexdigest() for name in GOLD_SCHEMAS}
            atomic_json(staging / "gold" / "latest_generation.json", manifest)
            final = self.cache / "generations" / generation
            final.parent.mkdir(parents=True, exist_ok=True)
            # Reader contract: one atomic pointer switches all ten marts together.
            atomic_json(self.cache / "current.json", {"current_generation_id": generation,
                        "generation_path": str(final / "gold"), "mode": "live_public",
                        "last_synced_at": started})
            status.update(state="LIVE", message="Real public data published and validated.",
                          generation_id=generation, last_success_at=started,
                          records=summary["unique_silver_records"])
        except Exception as error:
            logger.error("Live refresh did not publish: %s", error)
            status.update(state="BLOCKED" if not previous.get("last_success_at") else "DEGRADED",
                          message=str(error) if isinstance(error, (ValueError, RuntimeError)) else "Refresh failed; inspect worker logs. The last good generation was retained.")
        finally:
            if owned_client:
                await client.aclose()
            # Recorded even when nothing was published
            rows = history + attempt_rows(status["sources"], generation, started)
            atomic_json(history_path, rows[-RUN_HISTORY_LIMIT:])
            status["completed_at"] = now()
            retry_seconds = self.interval
            if status["sources"] and all("NETWORK_POLICY" in (source.get("error") or "") for source in status["sources"]):
                retry_seconds = min(self.interval, 900)
            status["next_attempt_at"] = (datetime.now(timezone.utc) + timedelta(seconds=retry_seconds)).isoformat()
            atomic_json(self.state_path, status)
        return status


def main():
    # The optional collector is not used by the S3 deployment. Import its
    # POSIX process lock only when explicitly starting this collector.
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=int, default=21600, help="Refresh seconds (default six hours; minimum 900).")
    parser.add_argument("--max-records", type=int, default=1000)
    args = parser.parse_args()
    if args.interval < 900 or not 1 <= args.max_records <= 10000:
        parser.error("interval must be >=900; max-records must be 1..10000")
    DEFAULT_CACHE.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO)
    with (DEFAULT_CACHE / "live_worker.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(2, "A live refresh worker is already running.\n")
        stop = False
        def shutdown(*_):
            nonlocal stop
            stop = True
        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        worker = LiveRefresh(interval=args.interval, max_records=args.max_records)
        previous = read_json(worker.state_path)
        due = previous.get("next_attempt_at")
        while not stop:
            if args.once or not due or datetime.fromisoformat(due) <= datetime.now(timezone.utc):
                status = asyncio.run(worker.refresh())
                print(json.dumps(status, indent=2), flush=True)
                due = status["next_attempt_at"]
                if args.once:
                    return 0 if status["state"] == "LIVE" else 1
            time.sleep(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

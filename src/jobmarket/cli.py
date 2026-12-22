"""Command-Line Interface (CLI) for JobMarket Lakehouse."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

from jobmarket.adapters.registry import registry
from jobmarket.config.settings import settings
from jobmarket.ingestion.engine import IngestionEngine, IngestionResult
from jobmarket.models.verification import VerificationStatus
from jobmarket.storage.base import StorageBackend
from jobmarket.storage.local import LocalStorageBackend
from jobmarket.storage.s3 import (
    S3AccessDeniedError,
    S3BucketNotFoundError,
    S3StorageBackend,
    S3StorageError,
)


def load_boards(path: Optional[Path]) -> Dict[str, str]:
    """Load boards mapping from JSON file or boards.example.json if present."""
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Warning: Failed to parse boards file {path}: {e}")
    for candidate in [Path("boards.json"), Path("configs/boards.example.json"), Path("boards.example.json")]:
        if candidate.exists():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def create_storage_backend(
    storage_type: str = "local",
    output_dir: Path = Path("."),
    bucket_name: Optional[str] = None,
    profile_name: Optional[str] = None,
    region_name: Optional[str] = None
) -> StorageBackend:
    """Factory creating local or AWS S3 storage backend with proper configuration."""
    if storage_type.lower() == "s3":
        return S3StorageBackend(
            bucket_name=bucket_name,
            region_name=region_name or settings.aws_region,
            profile_name=profile_name or settings.aws_profile
        )
    return LocalStorageBackend(base_dir=output_dir)


async def run_verify(
    source: Optional[str] = None,
    all_sources: bool = False,
    boards_path: Optional[Path] = None,
    output_dir: Path = Path("."),
    timeout: float = 20.0,
    save_raw: bool = True
) -> int:
    """Run verification against one or all sources."""
    storage = LocalStorageBackend(base_dir=output_dir)
    engine = IngestionEngine(storage=storage, timeout=timeout)
    boards = load_boards(boards_path)

    print("=" * 80)
    print(" JobMarket Lakehouse — Production Cloud Data Platform")
    print(" API Verification & Health Check")
    print("=" * 80)

    if source:
        adapter = registry.get(source)
        if not adapter:
            print(f"Error: Unknown source '{source}'. Available: {', '.join(registry.list_names())}")
            return 1
        board_slug = boards.get(adapter.name) or adapter.meta.default_sample_slug
        print(f"Verifying source: {adapter.name} (board: {board_slug or 'none'})...")
        res = await engine.verify_source(adapter, board_slug=board_slug, save_raw=save_raw)
        results = [res]
    else:
        print(f"Verifying all {len(registry)} recruitment API sources asynchronously...")
        results = await engine.verify_all(boards=boards, save_raw=save_raw)

    print("\n" + "-" * 80)
    print(f"{'Source':<18} {'Status':<16} {'HTTP':<6} {'Jobs':<8} {'Board/Tenant':<16} {'Notes'}")
    print("-" * 80)
    for r in sorted(results, key=lambda x: (x.status.value != "WORKING", x.source)):
        http_code = str(r.http_status) if r.http_status is not None else "-"
        job_cnt = str(r.job_count) if r.job_count is not None else "-"
        board = r.board_slug or "-"
        note = r.error_message or r.notes or ""
        if len(note) > 30:
            note = note[:27] + "..."
        print(f"{r.source:<18} {r.status.value:<16} {http_code:<6} {job_cnt:<8} {board:<16} {note}")
    print("-" * 80)

    reports = engine.generate_reports(results)
    print(f"\n[OK] Reports generated:")
    print(f"  - JSON Report:     {reports['json']}")
    print(f"  - Markdown Report: {reports['markdown']}")

    working_count = sum(1 for r in results if r.status == VerificationStatus.WORKING)
    print(f"\nVerification summary: {working_count}/{len(results)} sources live and working.")
    return 0


async def run_storage_check(
    backend: str = "s3",
    bucket: Optional[str] = None,
    profile: Optional[str] = None,
    region: Optional[str] = None
) -> int:
    """Validate storage backend reachability, encryption, and bucket permissions."""
    print("=" * 80)
    print(" JobMarket Lakehouse — Storage Backend Health Check")
    print("=" * 80)

    if backend.lower() == "local":
        local_backend = LocalStorageBackend()
        print(f"Storage Backend : LOCAL")
        print(f"Raw Directory   : {local_backend.raw_dir.resolve()} (Exists: {local_backend.raw_dir.exists()})")
        print(f"Silver Directory: {local_backend.silver_dir.resolve()} (Exists: {local_backend.silver_dir.exists()})")
        print(f"Reports Dir     : {local_backend.reports_dir.resolve()} (Exists: {local_backend.reports_dir.exists()})")
        print("\n[OK] Local filesystem storage is ready.")
        return 0

    # S3 Backend Check
    s3_storage = S3StorageBackend(
        bucket_name=bucket,
        region_name=region,
        profile_name=profile
    )

    print(f"Storage Backend : AWS S3")
    print(f"Target Bucket   : {s3_storage.bucket_name or '(not configured)'}")
    print(f"AWS Region      : {s3_storage.region_name}")
    print(f"AWS Profile     : {s3_storage.profile_name or '(default)'}")

    if not s3_storage.bucket_name:
        print("\n[ERROR] Missing S3 bucket configuration.")
        print("Provide --bucket <name> or set S3_LAKEHOUSE_BUCKET in your environment/.env file.")
        return 1

    check_res = s3_storage.check_bucket_access()

    if check_res["is_accessible"]:
        print(f"\n[OK] Bucket '{s3_storage.bucket_name}' is accessible and authorized.")
        return 0
    else:
        err_code = check_res.get("error_code")
        err_msg = check_res.get("error_message")
        print(f"\n[FAILED] Bucket check failed:")
        print(f"  Error Code: {err_code}")
        print(f"  Message   : {err_msg}")

        if err_code == "NoSuchBucket":
            print("\nHint: The bucket has not been created yet. Deploy it via Terraform before ingesting to S3.")
        elif err_code == "AccessDenied":
            print("\nHint: Your AWS credentials lack s3:ListBucket / s3:GetBucketLocation permissions on this bucket.")
        return 1


async def run_ingest(
    source: Optional[str] = None,
    all_working: bool = False,
    storage_type: str = "local",
    bucket: Optional[str] = None,
    profile: Optional[str] = None,
    region: Optional[str] = None,
    boards_path: Optional[Path] = None,
    timeout: float = 20.0
) -> int:
    """Execute live data ingestion into Local or S3 Bronze and Silver layers."""
    print("=" * 80)
    print(" JobMarket Lakehouse — Live Data Ingestion Engine (Stage 2)")
    print("=" * 80)

    try:
        storage = create_storage_backend(
            storage_type=storage_type,
            bucket_name=bucket,
            profile_name=profile,
            region_name=region
        )
    except Exception as exc:
        print(f"[FATAL] Failed to initialize storage backend ({storage_type}): {exc}")
        return 1

    # Pre-flight check for S3
    if storage_type.lower() == "s3" and isinstance(storage, S3StorageBackend):
        print(f"Validating S3 destination: s3://{storage.bucket_name} in {storage.region_name}...")
        check_res = storage.check_bucket_access()
        if not check_res["is_accessible"]:
            print(f"[ERROR] S3 pre-flight check failed: {check_res['error_message']}")
            print("Cannot proceed with S3 ingestion. Check bucket name and AWS credentials.")
            return 1
        print(f"[OK] S3 pre-flight verified.")

    engine = IngestionEngine(storage=storage, timeout=timeout)
    boards = load_boards(boards_path)

    results: List[IngestionResult] = []

    if source:
        adapter = registry.get(source)
        if not adapter:
            print(f"Error: Unknown source '{source}'. Available: {', '.join(registry.list_names())}")
            return 1
        board_slug = boards.get(adapter.name) or adapter.meta.default_sample_slug
        print(f"Ingesting source: {adapter.name} (board: {board_slug or 'none'}) -> Storage: {storage_type.upper()}...")
        res = await engine.ingest_source(adapter, board_slug=board_slug)
        results = [res]
    elif all_working:
        print(f"Discovering and ingesting all verified WORKING sources -> Storage: {storage_type.upper()}...")
        results = await engine.ingest_all_working(boards=boards)
    else:
        print("Error: Specify either --source <name> or --all-working")
        return 1

    # Summary Table
    print("\n" + "-" * 80)
    print(f"{'Source':<18} {'Status':<12} {'Records':<8} {'Time (s)':<10} {'DQ Score':<10} {'Bronze Destination'}")
    print("-" * 80)
    failed_count = 0
    for r in results:
        status_str = r.status
        cnt_str = str(r.record_count)
        dur_str = f"{r.duration_seconds:.2f}"
        dq_str = f"{r.quality_score:.1f}%" if r.quality_score is not None else "-"
        loc = r.bronze_location or r.error_message or "-"
        if len(loc) > 40:
            loc = "..." + loc[-37:]
        if r.status != "SUCCESS":
            failed_count += 1
        print(f"{r.source:<18} {status_str:<12} {cnt_str:<8} {dur_str:<10} {dq_str:<10} {loc}")
    print("-" * 80)

    success_count = len(results) - failed_count
    print(f"\nIngestion summary: {success_count}/{len(results)} sources successfully ingested.")
    return 0 if failed_count == 0 else 1


async def run_orchestrate(
    action: str = "run",
    sources: Optional[List[str]] = None,
    storage: str = "local",
    bucket: Optional[str] = None,
    profile: str = "jobmarket",
    region: str = "us-east-1",
    dry_run: bool = False,
    sync_catalog: bool = False,
    resume_run_id: Optional[str] = None,
    timeout: float = 60.0,
    max_retries: int = 3,
    threshold: float = 75.0,
    max_records: Optional[int] = None,
    run_id: Optional[str] = None,
    max_total_records: Optional[int] = None,
    boards_path: Optional[Path] = None
) -> int:
    """Execute or inspect pipeline orchestration."""
    import time
    import uuid
    from jobmarket.orchestration.checkpoint import CheckpointManager
    from jobmarket.orchestration.models import PipelineRunConfig
    from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator

    if action == "status":
        mgr = CheckpointManager()
        if run_id:
            data = mgr.load_checkpoint(run_id)
            if data:
                print(json.dumps(data["report"], indent=2, default=str))
                return 0
            else:
                print(f"Error: Run ID '{run_id}' not found.")
                return 1
        else:
            cps = mgr.list_checkpoints()
            print(f"\nFound {len(cps)} pipeline checkpoints:")
            print(f"{'Run ID':<36} {'Status':<16} {'Started At'}")
            print("-" * 75)
            for cp in cps:
                print(f"{cp['run_id']:<36} {cp['status']:<16} {str(cp['started_at'])[:19]}")
            return 0

    cfg = PipelineRunConfig(
        run_id=resume_run_id or f"run_{int(time.time())}_{uuid.uuid4().hex[:6]}",
        sources=sources or [],
        storage_type=storage,
        bucket_name=bucket,
        aws_profile=profile,
        aws_region=region,
        dry_run=dry_run,
        sync_catalog=sync_catalog,
        timeout_seconds=timeout,
        max_retries=max_retries,
        quality_score_threshold=threshold,
        max_records_per_source=max_records,
        max_total_records=max_total_records,
        boards_path=str(boards_path) if boards_path else None
    )

    orchestrator = PipelineOrchestrator(config=cfg)
    report = await orchestrator.execute(resume_run_id=resume_run_id)

    print("\n" + "=" * 70)
    print(f"  Pipeline Run Summary: {report.run_id}")
    print(f"  Status:               {report.status}")
    print(f"  Duration:             {report.metrics.total_duration_seconds}s")
    print(f"  Valid Silver Records: {report.metrics.valid_silver_records}")
    print(f"  Duplicates Blocked:   {report.metrics.duplicate_records_prevented}")
    score = report.metrics.overall_quality_score
    print(f"  Quality Score:        {'not evaluated' if score is None else f'{score}%'}")
    print(f"  Gold Marts Created:   {len(report.metrics.gold_marts_created)}")
    print(f"  Checkpoint:           {report.checkpoint_path}")
    print("=" * 70)

    return 0 if report.status in ["SUCCESS", "DRY_RUN_COMPLETED"] else 1



def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="jobmarket",
        description="JobMarket Lakehouse - Cloud Data Platform CLI"
    )
    subparsers = parser.add_subparsers(dest="command")

    # 1. verify subcommand
    verify_parser = subparsers.add_parser("verify", help="Verify API sources and connectivity")
    verify_parser.add_argument("--all", action="store_true", help="Verify all 18 target sources")
    verify_parser.add_argument("--source", type=str, help="Verify specific source (e.g. greenhouse, lever)")
    verify_parser.add_argument("--boards", type=Path, help="Path to boards.json file")
    verify_parser.add_argument("--output", type=Path, default=Path("."), help="Workspace root directory")
    verify_parser.add_argument("--timeout", type=float, default=20.0, help="Request timeout in seconds")
    verify_parser.add_argument("--no-save-raw", action="store_false", dest="save_raw", help="Disable saving bronze payloads")

    # 2. ingest subcommand
    ingest_parser = subparsers.add_parser("ingest", help="Ingest job postings from live recruitment APIs")
    ingest_parser.add_argument("--source", type=str, help="Ingest single source (e.g. greenhouse)")
    ingest_parser.add_argument("--all-working", action="store_true", help="Ingest all verified working sources")
    ingest_parser.add_argument("--storage", type=str, default="local", choices=["local", "s3"], help="Storage backend (local or s3)")
    ingest_parser.add_argument("--bucket", type=str, help="Target S3 bucket name (for s3 storage)")
    ingest_parser.add_argument("--profile", type=str, default="jobmarket", help="AWS CLI profile name")
    ingest_parser.add_argument("--region", type=str, default="us-east-1", help="AWS region")
    ingest_parser.add_argument("--boards", type=Path, help="Path to boards.json mapping")
    ingest_parser.add_argument("--timeout", type=float, default=20.0, help="HTTP request timeout in seconds")

    # 3. storage-check subcommand
    storage_parser = subparsers.add_parser("storage-check", help="Validate storage backend reachability and configuration")
    storage_parser.add_argument("--backend", type=str, default="s3", choices=["s3", "local"], help="Storage backend to inspect")
    storage_parser.add_argument("--bucket", type=str, help="Target S3 bucket name")
    storage_parser.add_argument("--profile", type=str, default="jobmarket", help="AWS CLI profile name")
    storage_parser.add_argument("--region", type=str, default="us-east-1", help="AWS region")

    # 4. orchestrate subcommand
    orch_parser = subparsers.add_parser("orchestrate", help="Run or inspect automated lakehouse pipeline")
    orch_parser.add_argument("action", nargs="?", default="run", choices=["run", "status"], help="Orchestrator action (run or status)")
    orch_parser.add_argument("--sources", nargs="+", help="Specific sources to ingest (e.g. greenhouse himalayas)")
    orch_parser.add_argument("--storage", type=str, default="local", choices=["local", "s3"], help="Storage backend")
    orch_parser.add_argument("--bucket", type=str, help="Target S3 bucket name")
    orch_parser.add_argument("--profile", type=str, default="jobmarket", help="AWS CLI profile name")
    orch_parser.add_argument("--region", type=str, default="us-east-1", help="AWS region")
    orch_parser.add_argument("--dry-run", action="store_true", help="Execute in dry-run mode without external mutations")
    orch_parser.add_argument("--resume", type=str, help="Run ID of previous checkpoint to resume from")
    orch_parser.add_argument("--run-id", type=str, help="Specific run ID for status check")
    orch_parser.add_argument("--timeout", type=float, default=60.0, help="Per-source request timeout in seconds")
    orch_parser.add_argument("--max-retries", type=int, default=3, help="Max retry attempts for transient errors")
    orch_parser.add_argument("--threshold", type=float, default=75.0, help="Minimum data quality score threshold")
    orch_parser.add_argument("--max-records", type=int, help="Maximum number of records to ingest per source")
    orch_parser.add_argument("--max-total-records", type=int, help="Maximum records across all sources in one run")
    orch_parser.add_argument("--boards", type=Path, help="Company board file (default: configs/live_boards.json)")
    orch_parser.add_argument("--sync-catalog", action="store_true", help="Synchronize Silver Iceberg and Gold tables to AWS Glue Catalog")

    args = parser.parse_args()

    if args.command == "verify":
        all_sources = getattr(args, "all", False)
        source = getattr(args, "source", None)
        boards = getattr(args, "boards", None)
        output = getattr(args, "output", Path("."))
        timeout = getattr(args, "timeout", 20.0)
        save_raw = getattr(args, "save_raw", True)

        if not source and not all_sources:
            all_sources = True

        exit_code = asyncio.run(run_verify(
            source=source,
            all_sources=all_sources,
            boards_path=boards,
            output_dir=output,
            timeout=timeout,
            save_raw=save_raw
        ))
        sys.exit(exit_code)

    elif args.command == "ingest":
        exit_code = asyncio.run(run_ingest(
            source=args.source,
            all_working=args.all_working,
            storage_type=args.storage,
            bucket=args.bucket,
            profile=args.profile,
            region=args.region,
            boards_path=args.boards,
            timeout=args.timeout
        ))
        sys.exit(exit_code)

    elif args.command == "storage-check":
        exit_code = asyncio.run(run_storage_check(
            backend=args.backend,
            bucket=args.bucket,
            profile=args.profile,
            region=args.region
        ))
        sys.exit(exit_code)

    elif args.command == "orchestrate":
        exit_code = asyncio.run(run_orchestrate(
            action=args.action,
            sources=args.sources,
            storage=args.storage,
            bucket=args.bucket,
            profile=args.profile,
            region=args.region,
            dry_run=args.dry_run,
            resume_run_id=args.resume,
            run_id=args.run_id,
            timeout=args.timeout,
            max_retries=args.max_retries,
            threshold=args.threshold,
            max_records=getattr(args, "max_records", None),
            max_total_records=getattr(args, "max_total_records", None),
            boards_path=getattr(args, "boards", None),
            sync_catalog=getattr(args, "sync_catalog", False)
        ))
        sys.exit(exit_code)


    else:
        # Default behavior: run verify --all
        exit_code = asyncio.run(run_verify(all_sources=True))
        sys.exit(exit_code)


if __name__ == "__main__":
    main()

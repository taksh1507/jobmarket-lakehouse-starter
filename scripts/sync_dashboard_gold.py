"""
scripts/sync_dashboard_gold.py

Read-only synchronization tool to mirror validated AWS S3 Gold analytical datasets
into a local versioned cache for the JobMarket Intelligence dashboard.

Guarantees:
1. Zero AWS writes: executes only read-only S3 operations (get_object / list_objects_v2).
2. Atomic Generation Promotion: stages files before committing to .cache/jobmarket/current.json.
3. Mid-sync Generation Invalidation: re-reads manifest post-download to verify generation stability.
4. Schema & Data Validation: verifies pyarrow readability for all 10 Gold marts.
5. Graceful Local Fallback: can bootstrap from local data/gold if S3 is unreachable.
"""
import argparse
import io
import json
import logging
import os
import shutil
import sys
import time
import uuid
import hashlib
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import boto3
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound
from botocore.config import Config
import pyarrow.parquet as pq

# Permit direct execution from the repository root without an editable install.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard.data.validator import validate_gold_bundle

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger("sync_dashboard_gold")

EXPECTED_GOLD_DATASETS = [
    "gold_daily_hiring_trends",
    "gold_company_hiring_volume",
    "gold_source_posting_distribution",
    "gold_remote_vs_onsite",
    "gold_skill_demand",
    "gold_location_distribution",
    "gold_seniority_distribution",
    "gold_salary_benchmarks",
    "gold_source_reliability",
    "gold_data_quality_trends",
]


def get_s3_client(profile: Optional[str] = "jobmarket", region: str = "us-east-1"):
    """Initialize an authorized read-only Boto3 S3 client."""
    session = boto3.Session(profile_name=profile or None, region_name=region)
    return session.client("s3", config=Config(connect_timeout=10, read_timeout=30,
                     retries={"mode": "standard", "total_max_attempts": 4}))


@contextmanager
def sync_lock(cache):
    """OS-owned lock: released even if a worker is killed; shared by all syncs."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    with open(cache / "sync.lock", "a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            if handle.read(1) == b"":
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def read_object(s3, **kwargs):
    response = s3.get_object(**kwargs)
    try:
        return response["Body"].read(), response
    finally:
        response["Body"].close()


def sync_from_s3(
    bucket: str = "jobmarket-lakehouse-dev-3ef1081d",
    profile: Optional[str] = "jobmarket",
    region: str = "us-east-1",
    cache_base_dir: str = ".cache/jobmarket"
) -> Dict[str, Any]:
    with sync_lock(cache_base_dir):
        return _sync_from_s3(bucket, profile, region, cache_base_dir)


def _sync_from_s3(bucket, profile, region, cache_base_dir):
    """
    Downloads and validates the latest committed Gold generation from S3 into a local cache.
    """
    s3 = get_s3_client(profile=profile, region=region)
    cache_path = Path(cache_base_dir)
    generations_dir = cache_path / "generations"
    generations_dir.mkdir(parents=True, exist_ok=True)

    manifest_key = "gold/latest_generation.json"
    logger.info(f"Reading Gold generation manifest from s3://{bucket}/{manifest_key}")

    try:
        manifest_bytes, resp = read_object(s3, Bucket=bucket, Key=manifest_key)
        manifest_data = json.loads(manifest_bytes)
    except Exception as e:
        logger.error(f"Failed to retrieve {manifest_key} from S3: {e}")
        raise

    generation_id = manifest_data.get("generation_id")
    status = manifest_data.get("status")

    if not generation_id or status != "COMMITTED":
        raise ValueError(f"Invalid generation manifest status: id='{generation_id}', status='{status}'")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", generation_id):
        raise ValueError("Unsafe generation ID")

    datasets_meta = manifest_data.get("datasets", {})
    missing_datasets = [d for d in EXPECTED_GOLD_DATASETS if d not in datasets_meta]
    if missing_datasets:
        raise ValueError(f"Manifest missing expected datasets: {missing_datasets}")

    logger.info(f"Synchronizing COMMITTED generation: {generation_id} ({len(datasets_meta)} datasets)")

    # 1. Download to temporary staging directory
    staging_dir = cache_path / f"staging_{generation_id}_{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=True)

    downloaded_files: Dict[str, Dict[str, Any]] = {}
    datasets = {}
    object_heads = {}

    try:
        for ds_name in EXPECTED_GOLD_DATASETS:
            s3_key = f"gold/{ds_name}/{ds_name}.parquet"
            local_target = staging_dir / f"{ds_name}.parquet"
            logger.info(f"Downloading s3://{bucket}/{s3_key} -> {local_target}")

            # Existing deployment overwrites fixed keys. Pin each immutable S3
            # version and reject files newer than the committed manifest.
            meta = datasets_meta[ds_name]
            head_request = {"Bucket": bucket, "Key": s3_key}
            if meta.get("version_id"):
                head_request["VersionId"] = meta["version_id"]
            head = s3.head_object(**head_request)
            if not meta.get("version_id") and head["LastModified"] > resp["LastModified"]:
                raise ValueError(f"{ds_name}: object newer than committed manifest; retry after pipeline commits")
            object_heads[s3_key] = head
            request = {"Bucket": bucket, "Key": s3_key}
            if head.get("VersionId"):
                request["VersionId"] = head["VersionId"]
            else:
                request["IfMatch"] = head["ETag"]
            content, ds_resp = read_object(s3, **request)
            if meta.get("sha256") and hashlib.sha256(content).hexdigest() != meta["sha256"]:
                raise ValueError(f"{ds_name}: SHA-256 differs from committed manifest")
            local_target.write_bytes(content)

            # Validate Parquet format & readability immediately
            tbl = pq.read_table(local_target)
            meta = datasets_meta[ds_name]
            if len(tbl) != meta["records_count"] or len(content) != meta["file_size_bytes"]:
                raise ValueError(f"{ds_name}: row count or byte size differs from committed manifest")
            datasets[ds_name] = tbl.to_pandas()
            downloaded_files[ds_name] = {
                "rows_count": len(tbl),
                "bytes": len(content),
                "columns": [c.name for c in tbl.schema],
                "version_id": ds_resp.get("VersionId"),
                "etag": ds_resp.get("ETag"),
                "sha256": hashlib.sha256(content).hexdigest(),
            }

        validation = validate_gold_bundle(datasets, manifest_data)
        if not validation.is_valid:
            raise ValueError(f"Gold contract validation failed: {validation.errors}")

        # 2. Re-read remote manifest to ensure generation was not mutated mid-download
        re_bytes, re_resp = read_object(s3, Bucket=bucket, Key=manifest_key)
        re_manifest = json.loads(re_bytes)
        if re_bytes != manifest_bytes or re_resp.get("VersionId") != resp.get("VersionId"):
            raise RuntimeError(
                f"Generation changed during download! Initial: {generation_id}, New: {re_manifest.get('generation_id')}"
            )
        for key, head in object_heads.items():
            name = key.split("/")[1]
            if datasets_meta[name].get("version_id"):
                continue
            latest = s3.head_object(Bucket=bucket, Key=key)
            if (latest.get("VersionId"), latest["ETag"]) != (head.get("VersionId"), head["ETag"]):
                raise ValueError(f"Object changed during synchronization: {key}")

        # 3. Promote staging directory to permanent generation directory
        # Never modify a directory referenced by readers, even for a re-sync.
        target_gen_dir = generations_dir / f"{generation_id}_{uuid.uuid4().hex}"

        # Save metadata and validation summary inside generation directory
        gen_meta_file = staging_dir / "generation_manifest.json"
        with open(gen_meta_file, "w", encoding="utf-8") as f:
            json.dump(manifest_data, f, indent=2)

        summary = {
            "generation_id": generation_id,
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "source_bucket": bucket,
            "status": "VALIDATED",
            "datasets_synced": len(downloaded_files),
            "files": downloaded_files,
        }
        with open(staging_dir / "validation_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        staging_dir.replace(target_gen_dir)

        # 4. Atomically point current.json to the promoted generation
        current_pointer = {
            "current_generation_id": generation_id,
            "generation_path": str(target_gen_dir.resolve().as_posix()),
            "last_synced_at": datetime.now(timezone.utc).isoformat(),
            "mode": "s3_synced",
        }
        current_file = cache_path / "current.json"
        temp_current = current_file.with_suffix(".tmp")
        with open(temp_current, "w", encoding="utf-8") as f:
            json.dump(current_pointer, f, indent=2)
        temp_current.replace(current_file)

        logger.info(f"SUCCESS: Promoted generation {generation_id} as current dashboard cache.")
        return summary

    except Exception as e:
        logger.error(f"Synchronization failed: {e}")
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        raise


def bootstrap_from_local_gold(
    source_dir: str = "data/gold",
    cache_base_dir: str = ".cache/jobmarket"
) -> Dict[str, Any]:
    with sync_lock(cache_base_dir):
        return _bootstrap_from_local_gold(source_dir, cache_base_dir)


def _bootstrap_from_local_gold(source_dir, cache_base_dir):
    """
    Bootstraps the local cache from existing local Gold directory without AWS credentials.
    """
    src_path = Path(source_dir)
    cache_path = Path(cache_base_dir)
    generations_dir = cache_path / "generations"
    generations_dir.mkdir(parents=True, exist_ok=True)

    gen_manifest_path = src_path / "latest_generation.json"
    if gen_manifest_path.exists():
        with open(gen_manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        gen_id = manifest_data.get("generation_id", f"local_gen_{int(time.time())}")
    else:
        raise ValueError("Local bootstrap requires the real committed generation manifest")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", gen_id) or manifest_data.get("status") != "COMMITTED":
        raise ValueError("Invalid local generation manifest")

    target_gen_dir = generations_dir / f"{gen_id}_{uuid.uuid4().hex}"
    target_gen_dir.mkdir(parents=True, exist_ok=True)

    files_info = {}
    datasets = {}
    for ds_name in EXPECTED_GOLD_DATASETS:
        src_file = src_path / f"{ds_name}.parquet"
        if not src_file.exists():
            # Check nested structure gold/{name}/{name}.parquet
            nested_src = src_path / ds_name / f"{ds_name}.parquet"
            if nested_src.exists():
                src_file = nested_src
            else:
                logger.warning(f"Dataset {ds_name}.parquet not found in {source_dir}")
                continue

        dest_file = target_gen_dir / f"{ds_name}.parquet"
        shutil.copy2(src_file, dest_file)
        tbl = pq.read_table(dest_file)
        datasets[ds_name] = tbl.to_pandas()
        files_info[ds_name] = {
            "rows_count": len(tbl),
            "bytes": dest_file.stat().st_size,
            "columns": [c.name for c in tbl.schema],
        }

    validation = validate_gold_bundle(datasets, manifest_data)
    if not validation.is_valid:
        raise ValueError(f"Local Gold validation failed: {validation.errors}")

    with open(target_gen_dir / "generation_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    summary = {
        "generation_id": gen_id,
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "source_directory": str(src_path.resolve()),
        "status": "VALIDATED",
        "datasets_synced": len(files_info),
        "files": files_info,
    }
    with open(target_gen_dir / "validation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    current_pointer = {
        "current_generation_id": gen_id,
        "generation_path": str(target_gen_dir.resolve().as_posix()),
        "last_synced_at": datetime.now(timezone.utc).isoformat(),
        "mode": "local_bootstrap",
    }
    current_file = cache_path / "current.json"
    temp_current = current_file.with_suffix(".tmp")
    with open(temp_current, "w", encoding="utf-8") as f:
        json.dump(current_pointer, f, indent=2)
    temp_current.replace(current_file)

    logger.info(f"Bootstrapped local generation {gen_id} into dashboard cache.")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Synchronize Gold analytical datasets for JobMarket Dashboard.")
    parser.add_argument("--profile", default="jobmarket", help="AWS profile name")
    parser.add_argument("--bucket", default="jobmarket-lakehouse-dev-3ef1081d", help="S3 bucket name")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument("--cache-dir", default=".cache/jobmarket", help="Target local cache directory")
    parser.add_argument("--local-fallback", action="store_true", help="Bootstrap from data/gold if S3 fails")
    parser.add_argument("--from-local-dir", default=None, help="Explicitly bootstrap from local folder")
    args = parser.parse_args()

    if args.from_local_dir:
        logger.info(f"Bootstrapping cache from local directory: {args.from_local_dir}")
        bootstrap_from_local_gold(source_dir=args.from_local_dir, cache_base_dir=args.cache_dir)
        return

    try:
        sync_from_s3(
            bucket=args.bucket,
            profile=args.profile,
            region=args.region,
            cache_base_dir=args.cache_dir
        )
    except Exception as e:
        logger.error(f"S3 synchronization failed: {e}")
        if args.local_fallback:
            logger.info("Attempting local fallback to data/gold...")
            bootstrap_from_local_gold(source_dir="data/gold", cache_base_dir=args.cache_dir)
        else:
            sys.exit(1)


if __name__ == "__main__":
    main()


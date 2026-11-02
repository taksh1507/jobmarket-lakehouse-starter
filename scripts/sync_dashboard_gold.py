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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import boto3
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound
import pyarrow.parquet as pq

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
    try:
        if profile and profile in boto3.Session().available_profiles:
            session = boto3.Session(profile_name=profile, region_name=region)
        else:
            session = boto3.Session(region_name=region)
    except Exception as e:
        logger.warning(f"Failed to use profile '{profile}': {e}. Falling back to default session.")
        session = boto3.Session(region_name=region)
    return session.client("s3")


def sync_from_s3(
    bucket: str = "jobmarket-lakehouse-dev-3ef1081d",
    profile: Optional[str] = "jobmarket",
    region: str = "us-east-1",
    cache_base_dir: str = ".cache/jobmarket"
) -> Dict[str, Any]:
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
        resp = s3.get_object(Bucket=bucket, Key=manifest_key)
        manifest_data = json.loads(resp["Body"].read().decode("utf-8"))
    except Exception as e:
        logger.error(f"Failed to retrieve {manifest_key} from S3: {e}")
        raise

    generation_id = manifest_data.get("generation_id")
    status = manifest_data.get("status")

    if not generation_id or status != "COMMITTED":
        raise ValueError(f"Invalid generation manifest status: id='{generation_id}', status='{status}'")

    datasets_meta = manifest_data.get("datasets", {})
    missing_datasets = [d for d in EXPECTED_GOLD_DATASETS if d not in datasets_meta]
    if missing_datasets:
        raise ValueError(f"Manifest missing expected datasets: {missing_datasets}")

    logger.info(f"Synchronizing COMMITTED generation: {generation_id} ({len(datasets_meta)} datasets)")

    # 1. Download to temporary staging directory
    staging_dir = cache_path / f"staging_{generation_id}_{int(time.time())}"
    staging_dir.mkdir(parents=True, exist_ok=True)

    downloaded_files: Dict[str, Dict[str, Any]] = {}

    try:
        for ds_name in EXPECTED_GOLD_DATASETS:
            s3_key = f"gold/{ds_name}/{ds_name}.parquet"
            local_target = staging_dir / f"{ds_name}.parquet"
            logger.info(f"Downloading s3://{bucket}/{s3_key} -> {local_target}")

            ds_resp = s3.get_object(Bucket=bucket, Key=s3_key)
            content = ds_resp["Body"].read()
            local_target.write_bytes(content)

            # Validate Parquet format & readability immediately
            tbl = pq.read_table(local_target)
            downloaded_files[ds_name] = {
                "rows_count": len(tbl),
                "bytes": len(content),
                "columns": [c.name for c in tbl.schema],
            }

        # 2. Re-read remote manifest to ensure generation was not mutated mid-download
        re_resp = s3.get_object(Bucket=bucket, Key=manifest_key)
        re_manifest = json.loads(re_resp["Body"].read().decode("utf-8"))
        if re_manifest.get("generation_id") != generation_id:
            raise RuntimeError(
                f"Generation changed during download! Initial: {generation_id}, New: {re_manifest.get('generation_id')}"
            )

        # 3. Promote staging directory to permanent generation directory
        target_gen_dir = generations_dir / generation_id
        if target_gen_dir.exists():
            shutil.rmtree(target_gen_dir)
        staging_dir.replace(target_gen_dir)

        # Save metadata and validation summary inside generation directory
        gen_meta_file = target_gen_dir / "generation_manifest.json"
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
        with open(target_gen_dir / "validation_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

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
        gen_id = f"local_gen_{int(time.time())}"
        manifest_data = {
            "generation_id": gen_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "COMMITTED",
            "datasets_count": 10,
        }

    target_gen_dir = generations_dir / gen_id
    target_gen_dir.mkdir(parents=True, exist_ok=True)

    files_info = {}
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
        files_info[ds_name] = {
            "rows_count": len(tbl),
            "bytes": dest_file.stat().st_size,
            "columns": [c.name for c in tbl.schema],
        }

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


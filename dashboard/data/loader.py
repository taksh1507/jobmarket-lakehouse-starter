"""
dashboard/data/loader.py

Unified data loader for the JobMarket Intelligence dashboard.
Dispatches across S3-synced local cache, direct local Gold directory, or synthetic demo fixtures.
"""
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import pyarrow.parquet as pq

from dashboard.config import (
    CACHE_DIR,
    CURRENT_JSON,
    DATA_MODE,
    EXPECTED_GOLD_DATASETS,
    LOCAL_GOLD_DIR,
)
from dashboard.data.validator import ValidationReport, validate_gold_bundle
from dashboard.fixtures.demo_fixtures import generate_demo_gold_datasets, get_demo_manifest

logger = logging.getLogger("dashboard.loader")


@dataclass
class DataBundle:
    datasets: Dict[str, pd.DataFrame]
    manifest: Dict[str, Any]
    generation_id: str
    generation_timestamp: Optional[datetime]
    cache_mode: str
    last_synced_at: Optional[datetime]
    validation_report: ValidationReport

    def get(self, name: str) -> pd.DataFrame:
        """Safely return a dataset dataframe or empty dataframe if missing."""
        if name in self.datasets:
            return self.datasets[name]
        logger.warning(f"Requested dataset '{name}' not found in loaded bundle.")
        return pd.DataFrame()


def parse_iso_timestamp(ts_str: Optional[str]) -> Optional[datetime]:
    """Safely parse ISO 8601 timestamp string into timezone-aware datetime."""
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def load_from_parquet_dir(directory: Path) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Any]]:
    """Read all available Gold Parquet datasets and manifest from a directory."""
    datasets: Dict[str, pd.DataFrame] = {}

    for ds_name in EXPECTED_GOLD_DATASETS:
        p_file = directory / f"{ds_name}.parquet"
        if not p_file.exists():
            # Check nested structure
            nested = directory / ds_name / f"{ds_name}.parquet"
            if nested.exists():
                p_file = nested

        if p_file.exists():
            try:
                tbl = pq.read_table(p_file)
                datasets[ds_name] = tbl.to_pandas()
            except Exception as e:
                logger.error(f"Failed to read Parquet dataset {p_file}: {e}")
                datasets[ds_name] = pd.DataFrame()
        else:
            logger.warning(f"Parquet dataset {ds_name} missing from {directory}")
            datasets[ds_name] = pd.DataFrame()

    manifest: Dict[str, Any] = {}
    manifest_file = directory / "generation_manifest.json"
    if not manifest_file.exists():
        manifest_file = directory / "latest_generation.json"

    if manifest_file.exists():
        try:
            with open(manifest_file, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception as e:
            logger.warning(f"Failed to read generation manifest at {manifest_file}: {e}")

    return datasets, manifest


def load_dashboard_data(mode: Optional[str] = None) -> DataBundle:
    """
    Load Gold datasets according to configured mode.
    Priority:
    1. Explicit 'demo' mode -> deterministic synthetic fixtures.
    2. Cached generation from .cache/jobmarket/current.json -> S3-synced generation.
    3. Fallback to local data/gold -> raw local lakehouse storage.
    """
    resolved_mode = (mode or DATA_MODE).lower()

    # 1. Demo Mode
    if resolved_mode == "demo":
        logger.info("Engaging DEMO mode: loading deterministic synthetic fixtures.")
        datasets = generate_demo_gold_datasets()
        manifest = get_demo_manifest()
        validation = validate_gold_bundle(datasets, manifest)
        return DataBundle(
            datasets=datasets,
            manifest=manifest,
            generation_id=manifest["generation_id"],
            generation_timestamp=datetime.now(timezone.utc),
            cache_mode="demo",
            last_synced_at=datetime.now(timezone.utc),
            validation_report=validation,
        )

    # 2. Local Cache (Promoted S3-synced generation)
    if CURRENT_JSON.exists():
        try:
            with open(CURRENT_JSON, "r", encoding="utf-8") as f:
                current_info = json.load(f)

            gen_path = Path(current_info.get("generation_path", ""))
            if gen_path.exists():
                logger.info(f"Loading cached generation from {gen_path}")
                datasets, manifest = load_from_parquet_dir(gen_path)
                gen_id = current_info.get("current_generation_id", manifest.get("generation_id", "unknown"))
                gen_ts = parse_iso_timestamp(manifest.get("created_at"))
                synced_ts = parse_iso_timestamp(current_info.get("last_synced_at"))

                validation = validate_gold_bundle(datasets, manifest)
                if manifest.get("generation_id") != gen_id:
                    raise ValueError("Pointer and manifest generation IDs differ")
                return DataBundle(
                    datasets=datasets,
                    manifest=manifest,
                    generation_id=gen_id,
                    generation_timestamp=gen_ts,
                    cache_mode=current_info.get("mode", "s3_synced"),
                    last_synced_at=synced_ts,
                    validation_report=validation,
                )
        except Exception as e:
            if resolved_mode in ("live", "s3_synced"):
                raise ValueError("Active real generation pointer could not be loaded") from e
            logger.error(f"Failed to load from current.json pointer: {e}. Falling back to data/gold.")

    # 3. Direct Local Fallback (data/gold)
    if LOCAL_GOLD_DIR.exists():
        logger.info(f"Loading directly from local lakehouse directory {LOCAL_GOLD_DIR}")
        datasets, manifest = load_from_parquet_dir(LOCAL_GOLD_DIR)
        gen_id = manifest.get("generation_id", "local_unversioned")
        gen_ts = parse_iso_timestamp(manifest.get("created_at"))

        validation = validate_gold_bundle(datasets, manifest)
        return DataBundle(
            datasets=datasets,
            manifest=manifest,
            generation_id=gen_id,
            generation_timestamp=gen_ts,
            cache_mode="local_raw",
            last_synced_at=None,
            validation_report=validation,
        )

    if resolved_mode in ("live", "s3_synced"):
        raise ValueError("No validated real Gold generation is available")
    # Local-mode behavior: read the gold directory directly.
    logger.warning("No local datasets found! Falling back to DEMO mode fixtures.")
    return load_dashboard_data(mode="demo")

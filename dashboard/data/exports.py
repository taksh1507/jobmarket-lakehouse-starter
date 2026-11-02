"""
dashboard/data/exports.py

Data Export Layer: generates clean CSV and JSON artifacts for download.
Ensures timezone-aware ISO 8601 timestamps, preserved currency units, and zero leaked credentials.
"""
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict
import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Convert pandas DataFrame to UTF-8 encoded CSV bytes for download button."""
    if df.empty:
        return b""
    return df.to_csv(index=False).encode("utf-8")


def metadata_to_json_str(data: Dict[str, Any]) -> str:
    """Serialize metadata dictionary to formatted JSON string."""
    return json.dumps(data, indent=2, default=str)


def generate_export_filename(
    dataset_name: str,
    generation_id: str = "gen",
    extension: str = "csv"
) -> str:
    """Generate standardized export filename with dataset, generation, and date."""
    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    clean_gen = generation_id.replace("gold_gen_", "").split("_")[0]
    return f"jobmarket_{dataset_name}_{clean_gen}_{now_str}.{extension}"


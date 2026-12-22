"""Local filesystem implementation of Lakehouse storage backend."""
import json
from pathlib import Path
from typing import List, Optional
from jobmarket.config.settings import settings
from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.verification import RawPayload
from jobmarket.storage.base import StorageBackend


class LocalStorageBackend(StorageBackend):
    """Local file system storage engine for Stage 1."""

    def __init__(self, base_dir: Path = Path(".")):
        self.base_dir = base_dir
        self.raw_dir = base_dir / settings.data_raw_dir
        self.silver_dir = base_dir / settings.data_silver_dir
        self.reports_dir = base_dir / settings.reports_dir

        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.silver_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def save_raw(
        self,
        payload: RawPayload,
        record_count: Optional[int] = None,
        duration_seconds: float = 0.0
    ) -> str:
        """Save immutable raw payload to data/raw/{source}/{run_id}.json."""
        target_path = self.raw_dir / payload.source / f"{payload.run_id}.json"
        target_path.parent.mkdir(parents=True, exist_ok=True)
        data_to_save = payload.data
        target_path.write_text(
            json.dumps(data_to_save, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8"
        )
        return str(target_path)

    def save_silver(self, records: List[UnifiedJobPosting], source: str, run_id: str) -> str:
        """Save standardized silver records as JSONL/JSON."""
        target_path = self.silver_dir / f"{source}_{run_id}.json"
        data_to_save = [rec.get_silver_record() for rec in records]
        target_path.write_text(
            json.dumps(data_to_save, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8"
        )
        return str(target_path)

    def save_report(self, filename: str, content: str) -> str:
        """Save report file to reports directory."""
        target_path = self.reports_dir / filename
        target_path.write_text(content, encoding="utf-8")
        return str(target_path)


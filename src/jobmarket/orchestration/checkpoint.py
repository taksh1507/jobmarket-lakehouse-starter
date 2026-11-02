"""
State checkpointing, per-source incremental watermarking, and partial failure recovery.
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from jobmarket.orchestration.models import (
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageExecutionRecord,
    StageStatus,
)

logger = logging.getLogger(__name__)


class SourceCheckpoint(BaseModel):
    """
    Per-source incremental checkpoint model tracking high watermarks,
    cursors, and pagination state.
    """
    source: str
    last_successful_run_id: str
    last_successful_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    provider_cursor: Optional[str] = None
    provider_update_watermark: Optional[datetime] = None
    pagination_state: Dict[str, Any] = Field(default_factory=dict)
    last_processed_record_id: Optional[str] = None
    execution_status: str = "COMMITTED"
    records_processed: int = 0
    checkpoint_schema_version: str = "1.0.0"

    def model_dump_json_safe(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary with ISO timestamps."""
        return json.loads(self.model_dump_json())


class CheckpointManager:
    """
    Persists pipeline run checkpoints and per-source incremental watermarks
    to support auditability, failure recovery, and incremental CDC.
    """

    def __init__(self, checkpoint_dir: str = "data/checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.sources_dir = self.checkpoint_dir / "sources"
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.sources_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------------------
    # Pipeline Run Checkpoints
    # -------------------------------------------------------------------------

    def get_checkpoint_path(self, run_id: str) -> Path:
        """Derive standard checkpoint path for a run."""
        return self.checkpoint_dir / f"checkpoint_{run_id}.json"

    def save_checkpoint(
        self,
        report: PipelineRunReport,
        intermediate_state: Optional[Dict[str, Any]] = None
    ) -> Path:
        """Persist current execution report and state payload."""
        path = self.get_checkpoint_path(report.run_id)
        data = {
            "report": report.model_dump(mode="json"),
            "state": intermediate_state or {}
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        logger.debug(f"Saved pipeline checkpoint to {path}")
        return path

    def load_checkpoint(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Load saved checkpoint for a specific run ID."""
        path = self.get_checkpoint_path(run_id)
        if not path.exists():
            logger.warning(f"No checkpoint found at {path}")
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data
        except Exception as e:
            logger.error(f"Failed to load checkpoint from {path}: {e}")
            return None

    def list_checkpoints(self) -> List[Dict[str, Any]]:
        """List summary of all existing checkpoints."""
        checkpoints = []
        for path in sorted(self.checkpoint_dir.glob("checkpoint_*.json"), reverse=True):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                rep = data.get("report", {})
                checkpoints.append({
                    "run_id": rep.get("run_id"),
                    "status": rep.get("status"),
                    "started_at": rep.get("started_at"),
                    "completed_at": rep.get("completed_at"),
                    "path": str(path)
                })
            except Exception:
                pass
        return checkpoints

    def can_resume(self, run_id: str) -> bool:
        """Determine if a previous run has a valid checkpoint that can be resumed."""
        data = self.load_checkpoint(run_id)
        if not data:
            return False
        status = data.get("report", {}).get("status")
        return status in ["FAILED", "PARTIAL_SUCCESS", "RUNNING"]

    # -------------------------------------------------------------------------
    # Per-Source Incremental Watermarks (CDC)
    # -------------------------------------------------------------------------

    def get_source_checkpoint_path(self, source: str) -> Path:
        """Path for source watermark checkpoint."""
        return self.sources_dir / f"{source}_checkpoint.json"

    def load_source_checkpoint(self, source: str) -> Optional[SourceCheckpoint]:
        """
        Load persisted watermark checkpoint for an individual API source.
        Returns None if no checkpoint exists (safe bootstrap).
        Fails safely on corrupt/schema-mismatched files.
        """
        path = self.get_source_checkpoint_path(source)
        if not path.exists():
            logger.debug(f"No existing watermark checkpoint for source '{source}'. Bootstrapping.")
            return None

        try:
            with open(path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)

            # Version compatibility check
            version = raw_data.get("checkpoint_schema_version", "1.0.0")
            if not version.startswith("1."):
                logger.warning(f"Incompatible checkpoint version '{version}' for source '{source}'. Ignoring.")
                return None

            return SourceCheckpoint.model_validate(raw_data)
        except Exception as e:
            logger.error(f"Failed to read/validate source checkpoint at {path}: {e}. Falling back to bootstrap.")
            return None

    def commit_source_checkpoint(
        self,
        source: str,
        run_id: str,
        records_processed: int,
        provider_cursor: Optional[str] = None,
        provider_update_watermark: Optional[datetime] = None,
        pagination_state: Optional[Dict[str, Any]] = None,
        last_processed_record_id: Optional[str] = None,
        timestamp: Optional[datetime] = None
    ) -> SourceCheckpoint:
        """
        Atomically commits an updated watermark checkpoint for a source.
        Only called when downstream Silver Iceberg commit is confirmed durable.
        """
        now = timestamp or datetime.now(timezone.utc)
        checkpoint = SourceCheckpoint(
            source=source,
            last_successful_run_id=run_id,
            last_successful_timestamp=now,
            provider_cursor=provider_cursor,
            provider_update_watermark=provider_update_watermark,
            pagination_state=pagination_state or {},
            last_processed_record_id=last_processed_record_id,
            records_processed=records_processed,
            execution_status="COMMITTED",
            checkpoint_schema_version="1.0.0"
        )

        path = self.get_source_checkpoint_path(source)
        temp_path = path.with_suffix(".tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(checkpoint.model_dump_json_safe(), f, indent=2)
            # Atomic rename
            temp_path.replace(path)
            logger.info(f"Committed durable watermark checkpoint for source '{source}' (run_id={run_id})")
        except Exception as e:
            logger.error(f"Failed to commit source checkpoint to {path}: {e}")
            if temp_path.exists():
                temp_path.unlink()
            raise

        return checkpoint

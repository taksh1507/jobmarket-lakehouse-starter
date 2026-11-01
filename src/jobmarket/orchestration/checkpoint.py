"""
State checkpointing and partial failure recovery for pipeline orchestrator.
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from jobmarket.orchestration.models import (
    PipelineRunConfig,
    PipelineRunReport,
    PipelineStage,
    StageExecutionRecord,
    StageStatus,
)

logger = logging.getLogger(__name__)


class CheckpointManager:
    """Persists pipeline state after each stage to support auditability and recovery."""

    def __init__(self, checkpoint_dir: str = "data/checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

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


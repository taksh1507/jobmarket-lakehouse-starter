"""
State checkpointing, per-source incremental watermarking, and partial failure recovery.
Supports both local file persistence and durable S3 cloud checkpointing across ephemeral runners.
"""
import io
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import boto3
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
    Supports durable cross-runner persistence in S3 when s3_bucket is provided.
    """

    def __init__(
        self,
        checkpoint_dir: str = "data/checkpoints",
        s3_bucket: Optional[str] = None,
        aws_profile: Optional[str] = None
    ):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.sources_dir = self.checkpoint_dir / "sources"
        self.s3_bucket = s3_bucket
        self.aws_profile = aws_profile
        self._s3_client = None

        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.sources_dir.mkdir(parents=True, exist_ok=True)

    def _get_s3_client(self):
        """Create or return authorized S3 client."""
        if self._s3_client is not None:
            return self._s3_client
        try:
            if self.aws_profile and self.aws_profile in boto3.Session().available_profiles:
                session = boto3.Session(profile_name=self.aws_profile, region_name="us-east-1")
            else:
                session = boto3.Session(region_name="us-east-1")
        except Exception:
            session = boto3.Session(region_name="us-east-1")
        self._s3_client = session.client("s3")
        return self._s3_client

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

    def get_s3_source_checkpoint_key(self, source: str) -> str:
        """S3 object key for source watermark checkpoint."""
        return f"checkpoints/sources/{source}_checkpoint.json"

    def load_source_checkpoint(self, source: str) -> Optional[SourceCheckpoint]:
        """
        Load persisted watermark checkpoint for an individual API source.
        1. Checks local filesystem cache.
        2. If missing and s3_bucket is configured, fetches durable checkpoint from S3.
        Returns None if no checkpoint exists (safe bootstrap).
        Fails safely on corrupt/schema-mismatched files.
        """
        path = self.get_source_checkpoint_path(source)

        # 1. Try local cache
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
                version = raw_data.get("checkpoint_schema_version", "1.0.0")
                if not version.startswith("1."):
                    logger.warning(f"Incompatible checkpoint version '{version}' for source '{source}'.")
                    return None
                return SourceCheckpoint.model_validate(raw_data)
            except Exception as e:
                logger.error(f"Failed to read local source checkpoint at {path}: {e}")
                return None

        # 2. Try durable S3 location if configured
        if self.s3_bucket:
            try:
                s3 = self._get_s3_client()
                s3_key = self.get_s3_source_checkpoint_key(source)
                logger.info(f"Checking durable source checkpoint in s3://{self.s3_bucket}/{s3_key}")
                resp = s3.get_object(Bucket=self.s3_bucket, Key=s3_key)
                raw_data = json.loads(resp["Body"].read().decode("utf-8"))

                # Cache locally for performance
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(raw_data, f, indent=2)

                version = raw_data.get("checkpoint_schema_version", "1.0.0")
                if not version.startswith("1."):
                    return None
                return SourceCheckpoint.model_validate(raw_data)
            except Exception as e:
                logger.debug(f"No durable S3 checkpoint found for '{source}' (or read failed: {e}). Bootstrapping.")
                return None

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
        Writes locally and syncs to S3 if s3_bucket is configured.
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

        payload_dict = checkpoint.model_dump_json_safe()

        # 1. Local Atomic Write
        path = self.get_source_checkpoint_path(source)
        temp_path = path.with_suffix(".tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(payload_dict, f, indent=2)
            temp_path.replace(path)
            logger.info(f"Committed local watermark checkpoint for source '{source}' (run_id={run_id})")
        except Exception as e:
            logger.error(f"Failed to commit source checkpoint locally to {path}: {e}")
            if temp_path.exists():
                temp_path.unlink()
            raise

        # 2. Durable Cloud S3 Write if configured
        if self.s3_bucket:
            try:
                s3 = self._get_s3_client()
                s3_key = self.get_s3_source_checkpoint_key(source)
                s3.put_object(
                    Bucket=self.s3_bucket,
                    Key=s3_key,
                    Body=json.dumps(payload_dict, indent=2).encode("utf-8"),
                    ContentType="application/json"
                )
                logger.info(f"Committed durable watermark checkpoint to S3: s3://{self.s3_bucket}/{s3_key}")
            except Exception as e:
                logger.error(f"Failed to upload durable watermark checkpoint to S3: {e}")
                # Local write succeeded; do not crash orchestrator post-commit, but raise warning
                raise

        return checkpoint

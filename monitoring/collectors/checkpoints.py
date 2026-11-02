"""
monitoring/collectors/checkpoints.py

Collector for inspecting durable source incremental watermarks and CDC checkpoint files.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from monitoring.config import (
    CHECKPOINT_CRITICAL_HOURS,
    CHECKPOINT_WARNING_HOURS,
    LOCAL_CHECKPOINTS_DIR,
    PROJECT_ROOT,
)
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class CheckpointCollector:
    """Evaluates source incremental checkpoint durability, schema version, and watermark health."""

    def __init__(self, checkpoints_dir: Optional[Path] = None):
        self.checkpoints_dir = checkpoints_dir or LOCAL_CHECKPOINTS_DIR
        self.sources_dir = self.checkpoints_dir / "sources"
        self.fallback_sources_dirs = [
            PROJECT_ROOT / "data" / "stage5_7b_run_artifacts" / "controlled-run-artifacts" / "checkpoints" / "sources",
            PROJECT_ROOT / "data" / "stage5_6b_artifacts" / "scheduled-run-reports" / "checkpoints" / "sources",
            PROJECT_ROOT / "data" / "stage5_5b_artifacts" / "controlled-run-artifacts" / "checkpoints" / "sources",
        ]

    def _find_source_checkpoint(self, source: str) -> Optional[Path]:
        """Locate checkpoint file across local directories."""
        candidate = self.sources_dir / f"{source}_checkpoint.json"
        if candidate.exists():
            return candidate

        for f_dir in self.fallback_sources_dirs:
            cand = f_dir / f"{source}_checkpoint.json"
            if cand.exists():
                return cand
        return None

    def collect(self, environment: str = "local") -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []

        # We monitor arbeitnow as the validated production source with a durable checkpoint
        source = "arbeitnow"
        cp_path = self._find_source_checkpoint(source)

        if not cp_path or not cp_path.exists():
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_arbeitnow_exists",
                    check_name="Arbeitnow Durable Checkpoint Exists",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.WARNING,
                    severity=SeverityLevel.MEDIUM,
                    message="Durable source checkpoint for 'arbeitnow' was not found locally.",
                    evidence={"source": source, "searched_path": str(self.sources_dir)},
                    recommended_action="If this is a fresh clone, run sync or local checkpoint bootstrap.",
                )
            )
            return observations

        try:
            with open(cp_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_arbeitnow_parseable",
                    check_name="Arbeitnow Checkpoint Parseable",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.HIGH,
                    message=f"Arbeitnow checkpoint file is corrupt or unreadable: {e}",
                    evidence={"path": str(cp_path), "error": str(e)},
                    recommended_action="Inspect checkpoint JSON formatting and restore last valid commit.",
                )
            )
            return observations

        # Check Schema Version
        schema_version = data.get("checkpoint_schema_version", "unknown")
        if not schema_version.startswith("1."):
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_schema_version",
                    check_name="Checkpoint Schema Compatibility",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.HIGH,
                    message=f"Incompatible checkpoint schema version '{schema_version}'. Expected '1.x.x'.",
                    evidence={"schema_version": schema_version},
                    recommended_action="Migrate checkpoint file to schema version 1.0.0.",
                )
            )
        else:
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_schema_version",
                    check_name="Checkpoint Schema Compatibility",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message=f"Checkpoint schema version is valid ({schema_version}).",
                    evidence={"schema_version": schema_version},
                )
            )

        # Check Status and Watermark
        status_val = data.get("execution_status", "UNKNOWN")
        run_id = data.get("last_successful_run_id")
        records_proc = data.get("records_processed", 0)

        if status_val == "COMMITTED":
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_committed_status",
                    check_name="Checkpoint Execution Status",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message=f"Checkpoint is confirmed COMMITTED for run '{run_id}' ({records_proc} records processed).",
                    evidence={
                        "source": source,
                        "run_id": run_id,
                        "status": status_val,
                        "records_processed": records_proc,
                    },
                    run_id=run_id,
                )
            )
        else:
            observations.append(
                MonitoringObservation(
                    check_id="check_checkpoint_committed_status",
                    check_name="Checkpoint Execution Status",
                    component="checkpoint",
                    source=source,
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.HIGH,
                    message=f"Checkpoint for '{source}' is in uncommitted state: '{status_val}'.",
                    evidence={"source": source, "status": status_val, "run_id": run_id},
                    run_id=run_id,
                    recommended_action="Investigate whether previous run crashed before durable checkpoint commit.",
                )
            )

        # Future-dated watermark check
        timestamp_str = data.get("last_successful_timestamp")
        if timestamp_str:
            try:
                ts = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                now = datetime.now(timezone.utc)
                if ts > now:
                    observations.append(
                        MonitoringObservation(
                            check_id="check_checkpoint_future_watermark",
                            check_name="Checkpoint Watermark Temporal Sanity",
                            component="checkpoint",
                            source=source,
                            environment=environment,
                            status=CheckStatus.CRITICAL,
                            severity=SeverityLevel.HIGH,
                            message=f"Checkpoint has future-dated timestamp: {timestamp_str} (current time: {now.isoformat()}).",
                            evidence={"timestamp": timestamp_str, "now": now.isoformat()},
                            recommended_action="Verify runner system clock and correct corrupted checkpoint watermark.",
                        )
                    )
                else:
                    age_hours = (now - ts).total_seconds() / 3600.0
                    # Schedule-aware evaluation
                    observations.append(
                        MonitoringObservation(
                            check_id="check_checkpoint_freshness",
                            check_name="Checkpoint Age",
                            component="checkpoint",
                            source=source,
                            environment=environment,
                            status=CheckStatus.HEALTHY if age_hours <= CHECKPOINT_CRITICAL_HOURS else CheckStatus.WARNING,
                            severity=SeverityLevel.INFO if age_hours <= CHECKPOINT_CRITICAL_HOURS else SeverityLevel.LOW,
                            message=f"Checkpoint age is {age_hours:.1f} hours. (Scheduled live ingestion is disarmed).",
                            evidence={"age_hours": round(age_hours, 1), "scheduled_live_disarmed": True},
                        )
                    )
            except Exception:
                pass

        return observations


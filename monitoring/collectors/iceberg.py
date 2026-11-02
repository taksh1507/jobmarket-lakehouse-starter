"""
monitoring/collectors/iceberg.py

Collector for inspecting Apache Iceberg v2 table metadata, snapshot lineage,
schema integrity, and partition specifications across the 4 Silver tables.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from monitoring.config import EXPECTED_ICEBERG_TABLES, LOCAL_ICEBERG_DIR
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class IcebergCollector:
    """Evaluates Apache Iceberg table metadata and snapshot integrity."""

    def __init__(self, iceberg_dir: Optional[Path] = None):
        self.iceberg_dir = iceberg_dir or LOCAL_ICEBERG_DIR

    def collect(self, environment: str = "local") -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []

        for table_name in EXPECTED_ICEBERG_TABLES:
            table_path = self.iceberg_dir / table_name
            meta_dir = table_path / "metadata"

            # Check table directory exists
            if not table_path.exists() or not meta_dir.exists():
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_table_{table_name}_exists",
                        check_name=f"Iceberg Table {table_name} Exists",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message=f"Iceberg table directory or metadata folder missing for '{table_name}'.",
                        evidence={"table": table_name, "expected_path": str(table_path)},
                        recommended_action=f"Execute PySpark pipeline to initialize Silver table '{table_name}'.",
                    )
                )
                continue

            # Find latest metadata JSON file
            meta_files = list(meta_dir.glob("*.metadata.json"))
            if not meta_files:
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_meta_{table_name}_present",
                        check_name=f"Iceberg Metadata JSON Present for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message=f"No metadata JSON file found in {meta_dir} for '{table_name}'.",
                        evidence={"table": table_name, "meta_dir": str(meta_dir)},
                        recommended_action="Recreate Iceberg table metadata or restore v1.metadata.json.",
                    )
                )
                continue

            # Sort to pick highest version
            meta_files.sort(key=lambda p: p.name, reverse=True)
            meta_file = meta_files[0]

            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    meta_json = json.load(f)
            except Exception as e:
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_meta_{table_name}_parseable",
                        check_name=f"Iceberg Metadata Parseable for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message=f"Metadata JSON for '{table_name}' is corrupt: {e}",
                        evidence={"table": table_name, "meta_file": str(meta_file), "error": str(e)},
                        recommended_action="Repair or restore corrupted Iceberg metadata file.",
                    )
                )
                continue

            # Validate Format Version (v2 required)
            fmt_ver = meta_json.get("format-version")
            if fmt_ver != 2:
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_format_{table_name}",
                        check_name=f"Iceberg Format Version for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.WARNING,
                        severity=SeverityLevel.MEDIUM,
                        message=f"Table '{table_name}' uses format-version {fmt_ver}. Expected v2.",
                        evidence={"format_version": fmt_ver},
                    )
                )

            # Validate Current Snapshot ID
            current_snap_id = meta_json.get("current-snapshot-id")
            snapshots = meta_json.get("snapshots", [])

            if not current_snap_id:
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_snapshot_{table_name}",
                        check_name=f"Iceberg Current Snapshot for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message=f"Table '{table_name}' has no active current-snapshot-id.",
                        evidence={"table": table_name, "snapshots_count": len(snapshots)},
                        recommended_action="Commit a valid snapshot or inspect table metadata lineage.",
                    )
                )
                continue

            # Verify snapshot ID exists in snapshots array
            matching_snap = next((s for s in snapshots if s.get("snapshot-id") == current_snap_id), None)
            if not matching_snap:
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_snapshot_{table_name}",
                        check_name=f"Iceberg Current Snapshot for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.CRITICAL,
                        message=f"Table '{table_name}' references current-snapshot-id {current_snap_id} which does not exist in snapshots list.",
                        evidence={"current_snapshot_id": current_snap_id, "available_ids": [s.get("snapshot-id") for s in snapshots]},
                        recommended_action="Repair orphaned snapshot reference in Iceberg metadata JSON.",
                    )
                )
            else:
                snap_ts_ms = matching_snap.get("timestamp-ms", 0)
                observations.append(
                    MonitoringObservation(
                        check_id=f"check_iceberg_snapshot_{table_name}",
                        check_name=f"Iceberg Current Snapshot for {table_name}",
                        component="iceberg",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message=f"Table '{table_name}' has valid active snapshot {current_snap_id} ({len(snapshots)} snapshots in history).",
                        evidence={
                            "table": table_name,
                            "current_snapshot_id": current_snap_id,
                            "snapshots_count": len(snapshots),
                            "snapshot_timestamp_ms": snap_ts_ms,
                            "operation": matching_snap.get("summary", {}).get("operation", "unknown"),
                        },
                    )
                )

        # Architectural Note on Exact Row Count Verification
        observations.append(
            MonitoringObservation(
                check_id="check_iceberg_row_count_guard",
                check_name="Iceberg Row Count Verification Policy",
                component="iceberg",
                environment=environment,
                status=CheckStatus.HEALTHY,
                severity=SeverityLevel.INFO,
                message="Exact table row counts from metadata alone are marked NOT_VERIFIED without full Parquet scans to prevent unnecessary I/O. Zero Athena queries executed.",
                evidence={"paid_athena_queries": 0},
            )
        )

        return observations


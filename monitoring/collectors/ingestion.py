"""
monitoring/collectors/ingestion.py

Collector for monitoring pipeline execution health, stage completion,
record reconciliation, error categories, and run status history.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from monitoring.config import LOCAL_REPORTS_DIR, MAX_REJECTION_RATE_THRESHOLD, PROJECT_ROOT
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class IngestionCollector:
    """Collects and analyzes pipeline execution reports and stage metrics."""

    def __init__(self, reports_dir: Optional[Path] = None):
        self.reports_dir = reports_dir or LOCAL_REPORTS_DIR
        self.additional_report_dirs = [
            PROJECT_ROOT / "data" / "stage5_7b_run_artifacts" / "controlled-run-artifacts" / "reports",
            PROJECT_ROOT / "data" / "stage5_6b_artifacts" / "scheduled-run-reports" / "reports",
            PROJECT_ROOT / "data" / "stage5_5b_artifacts" / "controlled-run-artifacts" / "reports",
        ]

    def _find_all_reports(self) -> List[Path]:
        """Scan all known report directories for pipeline execution records."""
        paths: List[Path] = []
        if self.reports_dir.exists():
            paths.extend(self.reports_dir.glob("pipeline_run_*.json"))

        for add_dir in self.additional_report_dirs:
            if add_dir.exists():
                paths.extend(add_dir.glob("pipeline_run_*.json"))

        # Deduplicate by resolved file path
        unique = list({p.resolve(): p for p in paths}.values())
        return unique

    def collect(self, environment: str = "local") -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []
        report_files = self._find_all_reports()

        if not report_files:
            observations.append(
                MonitoringObservation(
                    check_id="check_pipeline_reports_present",
                    check_name="Pipeline Execution Reports Present",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.UNKNOWN,
                    severity=SeverityLevel.LOW,
                    message="No local pipeline execution reports found.",
                    evidence={"searched_dirs": [str(self.reports_dir)]},
                    recommended_action="Execute a local or dry-run pipeline orchestrator run to produce execution audit records.",
                )
            )
            return observations

        # Parse reports and sort by completed_at or started_at descending
        parsed_reports: List[Dict[str, Any]] = []
        for p in report_files:
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    data["_file_path"] = str(p)
                    parsed_reports.append(data)
            except Exception:
                continue

        if not parsed_reports:
            observations.append(
                MonitoringObservation(
                    check_id="check_pipeline_reports_valid",
                    check_name="Pipeline Reports Parseable",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.WARNING,
                    severity=SeverityLevel.MEDIUM,
                    message="Found pipeline report files but all failed JSON parsing.",
                    evidence={"count": len(report_files)},
                )
            )
            return observations

        parsed_reports.sort(
            key=lambda r: r.get("completed_at") or r.get("started_at") or "",
            reverse=True,
        )

        latest_run = parsed_reports[0]
        latest_run_id = latest_run.get("run_id", "unknown")
        latest_status = latest_run.get("status", "UNKNOWN")
        latest_stages = latest_run.get("stages", {})
        config = latest_run.get("config", {})

        # Observation 1: Latest Pipeline Run Status
        is_success = latest_status in ["SUCCESS", "COMPLETED", "DRY_RUN_COMPLETED"]
        if is_success:
            observations.append(
                MonitoringObservation(
                    check_id="check_pipeline_latest_run_status",
                    check_name="Latest Pipeline Execution Status",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message=f"Latest pipeline execution '{latest_run_id}' succeeded with status {latest_status}.",
                    evidence={
                        "run_id": latest_run_id,
                        "status": latest_status,
                        "started_at": latest_run.get("started_at"),
                        "completed_at": latest_run.get("completed_at"),
                        "dry_run": config.get("dry_run", False),
                    },
                    run_id=latest_run_id,
                )
            )
        else:
            err_msg = latest_run.get("error_message") or "Pipeline execution reported failure or incomplete status"
            observations.append(
                MonitoringObservation(
                    check_id="check_pipeline_latest_run_status",
                    check_name="Latest Pipeline Execution Status",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.CRITICAL,
                    message=f"Latest pipeline execution '{latest_run_id}' failed: {err_msg}",
                    evidence={
                        "run_id": latest_run_id,
                        "status": latest_status,
                        "error_message": err_msg,
                        "failed_stages": [s for s, v in latest_stages.items() if v.get("status") == "failed"],
                    },
                    run_id=latest_run_id,
                    recommended_action="Inspect run logs, error category, and intermediate checkpoint to remediate the failed stage.",
                )
            )

        # Observation 2: Execution Records Accounting & CDC
        silver_meta = latest_stages.get("silver_transformation", {}).get("metadata", {})
        if silver_meta:
            raw_count = silver_meta.get("raw_records", 0)
            inserted = silver_meta.get("inserted_records", 0)
            updated = silver_meta.get("updated_records", 0)
            unchanged = silver_meta.get("unchanged_records", 0)
            duplicates_prevented = silver_meta.get("duplicates_prevented", 0)
            total_silver = silver_meta.get("unique_silver_records", 0)

            observations.append(
                MonitoringObservation(
                    check_id="check_pipeline_record_accounting",
                    check_name="Pipeline Ingestion Record Accounting",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message=f"Run '{latest_run_id}' processed {raw_count} raw records (inserted: {inserted}, updated: {updated}, unchanged: {unchanged}, total Silver: {total_silver}).",
                    evidence={
                        "raw_records": raw_count,
                        "inserted_records": inserted,
                        "updated_records": updated,
                        "unchanged_records": unchanged,
                        "duplicates_prevented": duplicates_prevented,
                        "total_silver_postings": total_silver,
                    },
                    run_id=latest_run_id,
                )
            )

        # Observation 3: Data Quality Gate Compliance
        dq_stage = latest_stages.get("data_quality", {})
        if dq_stage:
            dq_meta = dq_stage.get("metadata", {})
            dq_score = dq_meta.get("average_quality_score", 100.0)
            gate_passed = dq_meta.get("gate_passed", True)
            dq_threshold = dq_meta.get("threshold", 75.0)

            if gate_passed and dq_score >= dq_threshold:
                observations.append(
                    MonitoringObservation(
                        check_id="check_pipeline_dq_gate",
                        check_name="Pipeline Data Quality Contract Gate",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message=f"Data quality contract score is {dq_score:.1f}% (meets >= {dq_threshold}% floor).",
                        evidence={"dq_score": dq_score, "threshold": dq_threshold, "gate_passed": gate_passed},
                        run_id=latest_run_id,
                    )
                )
            else:
                observations.append(
                    MonitoringObservation(
                        check_id="check_pipeline_dq_gate",
                        check_name="Pipeline Data Quality Contract Gate",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message=f"Data quality contract score {dq_score:.1f}% violated quality floor of {dq_threshold}%.",
                        evidence={"dq_score": dq_score, "threshold": dq_threshold, "gate_passed": gate_passed},
                        run_id=latest_run_id,
                        recommended_action="Inspect quarantined records and check for missing required fields in incoming batch.",
                    )
                )

        return observations


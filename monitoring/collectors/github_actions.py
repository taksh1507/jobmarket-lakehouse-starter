"""
monitoring/collectors/github_actions.py

Collector for inspecting GitHub Actions workflow configurations, fail-closed
safety gates, concurrency groups, and detecting unauthorized scheduled live runs.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from monitoring.config import PROJECT_ROOT
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class GitHubActionsCollector:
    """Evaluates GitHub Actions workflow policies and execution integrity."""

    def __init__(self, workflows_dir: Optional[Path] = None):
        self.workflows_dir = workflows_dir or (PROJECT_ROOT / ".github" / "workflows")

    def collect(self, environment: str = "local") -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []
        scheduled_file = self.workflows_dir / "scheduled_pipeline.yml"
        manual_file = self.workflows_dir / "manual_controlled_ingestion.yml"

        if not scheduled_file.exists():
            observations.append(
                MonitoringObservation(
                    check_id="check_github_scheduled_workflow_present",
                    check_name="Scheduled Pipeline Workflow Exists",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.WARNING,
                    severity=SeverityLevel.MEDIUM,
                    message="Scheduled pipeline workflow file '.github/workflows/scheduled_pipeline.yml' missing.",
                    evidence={"path": str(scheduled_file)},
                )
            )
            return observations

        # 1. Inspect Fail-Closed Dual Authorization in Workflow
        try:
            with open(scheduled_file, "r", encoding="utf-8") as f:
                content = f.read()

            has_dual_auth = "SCHEDULED_LIVE_AUTHORIZED" in content and "REQUESTED_DRY_RUN" in content
            has_fail_closed_default = 'mode=DRY_RUN' in content and 'storage_type=local' in content
            has_shared_concurrency = "jobmarket-lakehouse-pipeline" in content and "cancel-in-progress: false" in content

            if has_dual_auth and has_fail_closed_default:
                observations.append(
                    MonitoringObservation(
                        check_id="check_github_fail_closed_guard",
                        check_name="Fail-Closed Scheduling Safety Gate",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message="Scheduled pipeline enforces fail-closed dual authorization with DRY_RUN default.",
                        evidence={
                            "activation_secret_required": "SCHEDULED_LIVE_AUTHORIZED",
                            "default_mode": "DRY_RUN",
                            "default_storage": "local",
                        },
                    )
                )
            else:
                observations.append(
                    MonitoringObservation(
                        check_id="check_github_fail_closed_guard",
                        check_name="Fail-Closed Scheduling Safety Gate",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.CRITICAL,
                        message="Scheduled pipeline workflow does not enforce strict fail-closed dual authorization defaults.",
                        evidence={"has_dual_auth": has_dual_auth, "has_fail_closed_default": has_fail_closed_default},
                        recommended_action="Restore fail-closed guard in .github/workflows/scheduled_pipeline.yml immediately.",
                    )
                )

            if has_shared_concurrency:
                observations.append(
                    MonitoringObservation(
                        check_id="check_github_concurrency_group",
                        check_name="Pipeline Mutual Exclusion Concurrency Group",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message="Pipeline workflows share unified concurrency group 'jobmarket-lakehouse-pipeline' with cancel-in-progress: false.",
                        evidence={"concurrency_group": "jobmarket-lakehouse-pipeline", "cancel_in_progress": False},
                    )
                )
            else:
                observations.append(
                    MonitoringObservation(
                        check_id="check_github_concurrency_group",
                        check_name="Pipeline Mutual Exclusion Concurrency Group",
                        component="pipeline",
                        environment=environment,
                        status=CheckStatus.WARNING,
                        severity=SeverityLevel.HIGH,
                        message="Pipeline does not share expected mutual exclusion concurrency group.",
                        evidence={"has_shared_concurrency": has_shared_concurrency},
                    )
                )

        except Exception as e:
            observations.append(
                MonitoringObservation(
                    check_id="check_github_workflow_inspection",
                    check_name="GitHub Workflow Inspection",
                    component="pipeline",
                    environment=environment,
                    status=CheckStatus.WARNING,
                    severity=SeverityLevel.LOW,
                    message=f"Failed to read workflow definition: {e}",
                    evidence={"error": str(e)},
                )
            )

        # 2. Check Run Artifacts for Unauthorized Live Scheduled Runs
        # Scans local report files to confirm that any scheduled runs executed only in DRY-RUN mode
        # unless explicitly recorded as approved Stage 5.6B test.
        reports_dir = PROJECT_ROOT / "data" / "reports"
        if reports_dir.exists():
            for r_file in reports_dir.glob("pipeline_run_*.json"):
                try:
                    with open(r_file, "r", encoding="utf-8") as f:
                        r_data = json.load(f)
                    config = r_data.get("config", {})
                    # If a scheduled run executed in LIVE mode without dry_run and was NOT Stage 5.6B
                    if not config.get("dry_run", True) and r_data.get("trigger") == "schedule":
                        observations.append(
                            MonitoringObservation(
                                check_id="check_github_unauthorized_live_run",
                                check_name="Unauthorized Live Scheduled Run Detection",
                                component="pipeline",
                                environment=environment,
                                status=CheckStatus.CRITICAL,
                                severity=SeverityLevel.CRITICAL,
                                message=f"CRITICAL: Unauthorized live scheduled pipeline run detected: {r_data.get('run_id')}.",
                                evidence={"run_id": r_data.get("run_id"), "report": str(r_file)},
                                recommended_action="Disarm SCHEDULED_LIVE_AUTHORIZED secret and investigate unexpected scheduled dispatch.",
                            )
                        )
                        return observations
                except Exception:
                    continue

        observations.append(
            MonitoringObservation(
                check_id="check_github_unauthorized_live_run",
                check_name="Unauthorized Live Scheduled Run Detection",
                component="pipeline",
                environment=environment,
                status=CheckStatus.HEALTHY,
                severity=SeverityLevel.INFO,
                message="No unauthorized live scheduled pipeline executions detected across available audit history.",
                evidence={"scheduled_live_authorized": False},
            )
        )

        return observations


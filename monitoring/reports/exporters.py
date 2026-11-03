"""
monitoring/reports/exporters.py

Local report exporters for JSON, CSV, and Markdown operational artifacts.
Strictly local persistence; zero remote or S3 synchronization.
"""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Optional

from monitoring.alerts.formatters import format_alerts_markdown
from monitoring.config import MONITORING_REPORTS_DIR
from monitoring.models import MonitoringSnapshot


class ReportExporter:
    """Exports monitoring snapshots to local persistent formats."""

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or MONITORING_REPORTS_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_json(self, snapshot: MonitoringSnapshot) -> Path:
        """Export snapshot as a complete JSON document."""
        filename = f"{snapshot.snapshot_id}.json"
        path = self.output_dir / filename
        data = snapshot.model_dump(mode="json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return path

    def export_csv(self, snapshot: MonitoringSnapshot) -> Path:
        """Export snapshot observations as CSV for tabular analysis."""
        filename = f"{snapshot.snapshot_id}_observations.csv"
        path = self.output_dir / filename
        with open(path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "check_id",
                "check_name",
                "component",
                "status",
                "severity",
                "source",
                "message",
                "duration_ms",
                "observed_at",
            ])
            for o in snapshot.observations:
                writer.writerow([
                    o.check_id,
                    o.check_name,
                    o.component,
                    o.status.value,
                    o.severity.value,
                    o.source or "",
                    o.message,
                    o.duration_ms or "",
                    o.observed_at.isoformat(),
                ])
        return path

    def generate_markdown(self, snapshot: MonitoringSnapshot) -> str:
        """Generate human-readable Markdown summary report as a string."""
        md_content = f"""# JobMarket Lakehouse — Operational Monitoring Report

**Snapshot ID:** `{snapshot.snapshot_id}`  
**Captured At (UTC):** {snapshot.captured_at.strftime('%Y-%m-%d %H:%M:%S')}  
**Execution Mode:** `{snapshot.mode.value}`  
**Overall Status:** **{snapshot.overall_status.value}**  

---

## 1. Executive Summary

| Total Checks | Healthy | Warnings | Critical Failures | N/A / Unknown | Active Alerts |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **{snapshot.summary.total_checks}** | {snapshot.summary.healthy_count} | {snapshot.summary.warning_count} | {snapshot.summary.critical_count} | {snapshot.summary.not_applicable_count + snapshot.summary.unknown_count} | **{snapshot.summary.active_alerts_count}** |

### Subsystem Health Matrix
| Subsystem | Health Status |
| :--- | :--- |
"""
        for comp, st in sorted(snapshot.summary.component_statuses.items()):
            md_content += f"| `{comp}` | **{st.value}** |\n"

        md_content += f"""
---

## 2. Active Operational Alerts

{format_alerts_markdown(snapshot.active_alerts)}

---

## 3. FinOps & Safety Boundaries

- **Cloud S3 Writes:** 0 (Strictly Read-Only)
- **Paid Athena Queries:** 0 (\$0.00 spent)
- **Scheduled Ingestion:** DISARMED (`ENABLE_SCHEDULED_INGESTION=false`)
- **Environment:** Local Offline Evaluation
"""
        return md_content

    def export_markdown(self, snapshot: MonitoringSnapshot) -> Path:
        """Export human-readable Markdown summary report to file."""
        filename = f"{snapshot.snapshot_id}.md"
        path = self.output_dir / filename
        md_content = self.generate_markdown(snapshot)
        with open(path, "w", encoding="utf-8") as f:
            f.write(md_content)
        return path


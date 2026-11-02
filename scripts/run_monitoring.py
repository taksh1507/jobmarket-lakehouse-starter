"""
scripts/run_monitoring.py

CLI executable for running JobMarket Lakehouse operational monitoring evaluations,
inspecting component health, and exporting diagnostic reports.
"""
import argparse
import sys
from pathlib import Path

# Ensure repository root is on sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from monitoring.engine import MonitoringEngine
from monitoring.reports.exporters import ReportExporter
from monitoring.reports.summary import generate_console_summary
from monitoring.severity import CheckStatus, MonitoringMode


def main() -> int:
    parser = argparse.ArgumentParser(
        description="JobMarket Lakehouse Operational Monitoring & Health Inspection CLI"
    )
    parser.add_argument(
        "--mode",
        choices=["offline", "cloud-readonly", "demo"],
        default="offline",
        help="Monitoring execution mode (default: offline)",
    )
    parser.add_argument(
        "--format",
        choices=["console", "json", "csv", "markdown"],
        default="console",
        help="Output format (default: console)",
    )
    parser.add_argument(
        "--profile",
        default="jobmarket",
        help="AWS profile for cloud-readonly inspection (default: jobmarket)",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Save report to local reports/monitoring/ directory",
    )

    args = parser.parse_args()

    # Map string mode to MonitoringMode enum
    mode_map = {
        "offline": MonitoringMode.OFFLINE,
        "cloud-readonly": MonitoringMode.CLOUD_READONLY,
        "demo": MonitoringMode.DEMO,
    }
    selected_mode = mode_map[args.mode]

    # Initialize Engine & Run
    engine = MonitoringEngine(mode=selected_mode)
    snapshot = engine.run()

    # Output formatting
    if args.format == "console":
        summary_text = generate_console_summary(snapshot)
        print(summary_text)
    elif args.format == "json":
        print(snapshot.model_dump_json(indent=2))
    elif args.format == "markdown":
        exporter = ReportExporter()
        p = exporter.export_markdown(snapshot)
        with open(p, "r", encoding="utf-8") as f:
            print(f.read())
    elif args.format == "csv":
        exporter = ReportExporter()
        p = exporter.export_csv(snapshot)
        with open(p, "r", encoding="utf-8") as f:
            print(f.read())

    # Optional local file export
    if args.export and args.format == "console":
        exporter = ReportExporter()
        json_p = exporter.export_json(snapshot)
        md_p = exporter.export_markdown(snapshot)
        print(f"\n[OK] Reports exported locally:\n  JSON: {json_p}\n  Markdown: {md_p}")

    # Return exit code: 0 if healthy/warning/NA, 1 if critical
    return 1 if snapshot.overall_status == CheckStatus.CRITICAL else 0


if __name__ == "__main__":
    sys.exit(main())


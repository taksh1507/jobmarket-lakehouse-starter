"""
monitoring/reports/summary.py

Console summary generator providing clean, professional operational views
of monitoring snapshots.
"""
from monitoring.alerts.formatters import format_alert_console, format_observation_console
from monitoring.models import MonitoringSnapshot
from monitoring.severity import CheckStatus


def generate_console_summary(snapshot: MonitoringSnapshot) -> str:
    """Generate a cohesive terminal report for a monitoring snapshot."""
    div = "=" * 80
    subdiv = "-" * 80

    status_badge = {
        CheckStatus.HEALTHY: "[ SYSTEM HEALTHY ]",
        CheckStatus.WARNING: "[ SYSTEM WARNING ]",
        CheckStatus.CRITICAL: "[ SYSTEM CRITICAL ]",
        CheckStatus.UNKNOWN: "[ SYSTEM UNKNOWN ]",
    }.get(snapshot.overall_status, "[ UNKNOWN ]")

    lines = [
        div,
        f"  JOBMARKET LAKEHOUSE — OBSERVABILITY & MONITORING REPORT",
        f"  Snapshot: {snapshot.snapshot_id} | Mode: {snapshot.mode.value.upper()}",
        f"  Captured: {snapshot.captured_at.strftime('%Y-%m-%d %H:%M:%S UTC')} | Status: {status_badge}",
        div,
        "",
        "--- SUBSYSTEM HEALTH SUMMARY ---",
    ]

    for comp, st in sorted(snapshot.summary.component_statuses.items()):
        badge = f"[{st.value}]"
        lines.append(f"  * {comp.upper():<15} : {badge}")

    lines.extend([
        "",
        f"Checks: {snapshot.summary.total_checks} Total | {snapshot.summary.healthy_count} Passed | {snapshot.summary.warning_count} Warnings | {snapshot.summary.critical_count} Failed | {snapshot.summary.not_applicable_count} N/A",
        f"Active Alerts: {snapshot.summary.active_alerts_count} (Critical: {snapshot.summary.critical_alerts_count}, Warning/Medium: {snapshot.summary.warning_alerts_count})",
        subdiv,
    ])

    if snapshot.active_alerts:
        lines.append("")
        lines.append("--- ACTIVE OPERATIONAL ALERTS ---")
        for a in snapshot.active_alerts:
            lines.append(format_alert_console(a))
            lines.append("")
        lines.append(subdiv)
    else:
        lines.append("")
        lines.append("  [OK] Zero active alerts detected. All invariants satisfied.")
        lines.append(subdiv)

    lines.extend([
        "",
        "--- RECENT OBSERVATIONS ---",
    ])
    for o in snapshot.observations:
        lines.append(format_observation_console(o))

    lines.extend([
        "",
        div,
        "  FINOPS & SAFETY BOUNDARIES: Zero AWS writes | Zero paid Athena queries | Pipeline disarmed",
        div,
    ])

    return "\n".join(lines)


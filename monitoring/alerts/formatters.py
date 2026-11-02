"""
monitoring/alerts/formatters.py

Human-readable formatters for alerts, observations, and diagnostic runbook summaries.
"""
from typing import List
from monitoring.models import Alert, MonitoringObservation
from monitoring.severity import AlertState, CheckStatus, SeverityLevel


def format_alert_console(alert: Alert) -> str:
    """Format single alert for CLI console display."""
    sev_badge = f"[{alert.severity.value}]"
    state_badge = f"({alert.state.value})"
    lines = [
        f"==> ALERT {alert.alert_id} {sev_badge} {state_badge}",
        f"    Rule: {alert.rule_id} | Subsystem: {alert.component}",
        f"    Issue: {alert.description}",
        f"    Impact: {alert.impact}",
        f"    Action: {alert.recommended_action}",
        f"    Seen: {alert.occurrence_count}x (First: {alert.first_seen.strftime('%Y-%m-%d %H:%M:%S')}, Last: {alert.last_seen.strftime('%Y-%m-%d %H:%M:%S')})",
    ]
    return "\n".join(lines)


def format_observation_console(obs: MonitoringObservation) -> str:
    """Format single observation for CLI console display."""
    status_icon = {
        CheckStatus.HEALTHY: "[PASS]",
        CheckStatus.WARNING: "[WARN]",
        CheckStatus.CRITICAL: "[FAIL]",
        CheckStatus.UNKNOWN: "[UNKN]",
        CheckStatus.NOT_APPLICABLE: "[N/A ]",
    }.get(obs.status, "[????]")

    comp = f"[{obs.component.upper():<9}]"
    dur = f"({obs.duration_ms:.1f}ms)" if obs.duration_ms is not None else ""
    return f"{status_icon} {comp} {obs.check_name:<45} {dur} -> {obs.message}"


def format_alerts_markdown(alerts: List[Alert]) -> str:
    """Format active alerts as a clean GitHub-Flavored Markdown table."""
    if not alerts:
        return "*Zero active alerts. System operational and healthy.*"

    lines = [
        "| Severity | Alert ID | Subsystem | Issue Description | Recommended Runbook Action |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for a in alerts:
        sev = a.severity.value
        lines.append(f"| **{sev}** | `{a.alert_id}` | `{a.component}` | {a.description} | {a.recommended_action} |")
    return "\n".join(lines)


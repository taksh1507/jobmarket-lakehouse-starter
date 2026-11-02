"""
monitoring/alerts/evaluator.py

Alert evaluation pipeline tying together observation evaluation, rule checks,
persistent deduplication, and rolled-up health scoring.
"""
from typing import Dict, List, Optional, Tuple

from monitoring.models import Alert, ComponentHealthSummary, MonitoringObservation
from monitoring.rules import evaluate_all_rules
from monitoring.severity import AlertState, CheckStatus, SeverityLevel
from monitoring.storage.local_store import LocalMonitoringStore


class AlertEvaluator:
    """Evaluates rules and synchronizes alerts against the persistent local store."""

    def __init__(self, store: Optional[LocalMonitoringStore] = None):
        self.store = store or LocalMonitoringStore()

    def evaluate(
        self, observations: List[MonitoringObservation]
    ) -> Tuple[List[Alert], List[Alert], ComponentHealthSummary, CheckStatus]:
        """
        Evaluate observations against rules and reconcile with persistent store.
        Returns:
            active_alerts: Alerts currently firing or acknowledged
            resolved_alerts: Alerts that were previously active but cleared
            summary: ComponentHealthSummary totals
            overall_status: Worst-case system status (CRITICAL > WARNING > UNKNOWN > HEALTHY)
        """
        # 1. Run all deterministic rules
        candidate_alerts = evaluate_all_rules(observations)

        # 2. Reconcile with local SQLite store for deduplication & state transitions
        active_alerts, resolved_alerts = self.store.sync_alerts(candidate_alerts)

        # 3. Compute Component Health Summary
        total_checks = len(observations)
        healthy_count = sum(1 for o in observations if o.status == CheckStatus.HEALTHY)
        warning_count = sum(1 for o in observations if o.status == CheckStatus.WARNING)
        critical_count = sum(1 for o in observations if o.status == CheckStatus.CRITICAL)
        unknown_count = sum(1 for o in observations if o.status == CheckStatus.UNKNOWN)
        na_count = sum(1 for o in observations if o.status == CheckStatus.NOT_APPLICABLE)

        critical_alerts = sum(1 for a in active_alerts if a.severity == SeverityLevel.CRITICAL)
        warning_alerts = sum(1 for a in active_alerts if a.severity in [SeverityLevel.HIGH, SeverityLevel.MEDIUM])

        # Per-component status roll-up
        component_statuses: Dict[str, CheckStatus] = {}
        for o in observations:
            curr = component_statuses.get(o.component)
            if curr is None:
                component_statuses[o.component] = o.status
            elif o.status == CheckStatus.CRITICAL:
                component_statuses[o.component] = CheckStatus.CRITICAL
            elif o.status == CheckStatus.WARNING and curr != CheckStatus.CRITICAL:
                component_statuses[o.component] = CheckStatus.WARNING
            elif o.status == CheckStatus.UNKNOWN and curr not in [CheckStatus.CRITICAL, CheckStatus.WARNING]:
                component_statuses[o.component] = CheckStatus.UNKNOWN
            elif o.status == CheckStatus.HEALTHY and curr == CheckStatus.NOT_APPLICABLE:
                component_statuses[o.component] = CheckStatus.HEALTHY

        # Overall Status
        if critical_count > 0 or critical_alerts > 0:
            overall_status = CheckStatus.CRITICAL
        elif warning_count > 0 or warning_alerts > 0:
            overall_status = CheckStatus.WARNING
        elif unknown_count > 0 and healthy_count == 0:
            overall_status = CheckStatus.UNKNOWN
        else:
            overall_status = CheckStatus.HEALTHY

        summary = ComponentHealthSummary(
            total_checks=total_checks,
            healthy_count=healthy_count,
            warning_count=warning_count,
            critical_count=critical_count,
            unknown_count=unknown_count,
            not_applicable_count=na_count,
            active_alerts_count=len(active_alerts),
            critical_alerts_count=critical_alerts,
            warning_alerts_count=warning_alerts,
            component_statuses=component_statuses,
        )

        return active_alerts, resolved_alerts, summary, overall_status

"""
monitoring/engine.py

Core execution engine orchestrating collector execution, alert evaluation,
snapshot generation, and local persistence.
"""
from datetime import datetime, timezone
import logging
import uuid
from typing import Optional
import pandas as pd

from monitoring.alerts.evaluator import AlertEvaluator
from monitoring.collector_registry import CollectorRegistry
from monitoring.models import MonitoringSnapshot
from monitoring.severity import CheckStatus, MonitoringMode
from monitoring.storage.local_store import LocalMonitoringStore

logger = logging.getLogger("monitoring.engine")


class MonitoringEngine:
    """Unified coordinator for executing monitoring evaluations."""

    def __init__(
        self,
        mode: MonitoringMode = MonitoringMode.OFFLINE,
        store: Optional[LocalMonitoringStore] = None,
    ):
        self.mode = mode
        self.store = store or LocalMonitoringStore()
        self.registry = CollectorRegistry(mode=self.mode)
        self.evaluator = AlertEvaluator(store=self.store)

    def run(
        self,
        reliability_df: Optional[pd.DataFrame] = None,
        distribution_df: Optional[pd.DataFrame] = None,
    ) -> MonitoringSnapshot:
        """
        Execute an end-to-end monitoring evaluation.
        1. Collects observations across all registered collectors for current mode.
        2. Evaluates alert rules and synchronizes state transitions in SQLite store.
        3. Assembles and persists a point-in-time MonitoringSnapshot.
        """
        now = datetime.now(timezone.utc)
        snap_id = f"snap_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

        # 1. Collect Observations
        observations = self.registry.collect_all(
            reliability_df=reliability_df,
            distribution_df=distribution_df,
        )

        # 2. Evaluate Alerts & Roll up Summary
        active_alerts, resolved_alerts, summary, overall_status = self.evaluator.evaluate(observations)

        # 3. Assemble Snapshot
        snapshot = MonitoringSnapshot(
            snapshot_id=snap_id,
            mode=self.mode,
            captured_at=now,
            overall_status=overall_status,
            summary=summary,
            observations=observations,
            active_alerts=active_alerts,
            resolved_alerts=resolved_alerts,
            metadata={
                "environment": self.mode.value,
                "read_only": True,
                "zero_athena_queries": True,
                "zero_cloud_mutations": True,
            },
        )

        # 4. Persist to Local Store
        self.store.save_snapshot(snapshot)

        return snapshot


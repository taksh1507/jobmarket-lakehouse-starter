"""
monitoring/storage/local_store.py

SQLite-backed persistent local state store for alert lifecycle management,
deduplication, state transitions, operator acknowledgment, and historical monitoring snapshots.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from monitoring.config import MONITORING_DB_PATH, MONITORING_DIR
from monitoring.models import Alert, ComponentHealthSummary, MonitoringObservation, MonitoringSnapshot
from monitoring.severity import AlertState, CheckStatus, MonitoringMode, SeverityLevel


class LocalMonitoringStore:
    """Thread-safe SQLite store managing monitoring history and alert state transitions."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or MONITORING_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Create tables if they do not exist."""
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    rule_id TEXT NOT NULL,
                    component TEXT NOT NULL,
                    source TEXT,
                    resource_id TEXT,
                    severity TEXT NOT NULL,
                    state TEXT NOT NULL,
                    description TEXT NOT NULL,
                    impact TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    occurrence_count INTEGER NOT NULL,
                    resolution_timestamp TEXT,
                    acknowledged_at TEXT,
                    acknowledged_by TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    overall_status TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    observations_json TEXT NOT NULL,
                    active_alerts_count INTEGER NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def sync_alerts(self, candidate_alerts: List[Alert]) -> Tuple[List[Alert], List[Alert]]:
        """
        Deduplicate and transition alert states against persistent database.
        - Updates recurring active alerts (increments count, updates last_seen).
        - Escalates severity if candidate has higher severity.
        - Automatically resolves active alerts that are no longer firing.
        - Returns (active_alerts, resolved_alerts).
        """
        now_str = datetime.now(timezone.utc).isoformat()
        active_alerts: List[Alert] = []
        resolved_alerts: List[Alert] = []

        candidate_map = {a.alert_id: a for a in candidate_alerts}

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 1. Fetch all currently stored alerts (including resolved for reactivation check)
            cursor.execute("SELECT * FROM alerts")
            all_rows = {row["alert_id"]: dict(row) for row in cursor.fetchall()}

            # 2. Process all current candidate alerts
            for alert_id, cand in candidate_map.items():
                if alert_id in all_rows:
                    exist = all_rows[alert_id]
                    new_count = exist["occurrence_count"] + 1
                    exist_sev = SeverityLevel(exist["severity"])
                    new_sev = cand.severity

                    if exist["state"] == AlertState.RESOLVED.value:
                        # Re-activating a previously resolved alert
                        new_state = AlertState.ACTIVE.value
                        exist_sev = new_sev
                        cursor.execute(
                            """
                            UPDATE alerts SET
                                last_seen = ?,
                                occurrence_count = ?,
                                severity = ?,
                                state = ?,
                                evidence_json = ?,
                                description = ?,
                                impact = ?,
                                recommended_action = ?,
                                resolution_timestamp = NULL
                            WHERE alert_id = ?
                            """,
                            (
                                now_str,
                                new_count,
                                exist_sev.value,
                                new_state,
                                json.dumps(cand.evidence),
                                cand.description,
                                cand.impact,
                                cand.recommended_action,
                                alert_id,
                            ),
                        )
                    else:
                        # Active or Acknowledged: preserve ACKNOWLEDGED unless severity escalated
                        new_state = exist["state"]
                        sev_rank = {
                            SeverityLevel.INFO: 1,
                            SeverityLevel.LOW: 2,
                            SeverityLevel.MEDIUM: 3,
                            SeverityLevel.HIGH: 4,
                            SeverityLevel.CRITICAL: 5,
                        }
                        if sev_rank.get(new_sev, 0) > sev_rank.get(exist_sev, 0):
                            new_state = AlertState.ACTIVE.value
                            exist_sev = new_sev

                        cursor.execute(
                            """
                            UPDATE alerts SET
                                last_seen = ?,
                                occurrence_count = ?,
                                severity = ?,
                                state = ?,
                                evidence_json = ?,
                                description = ?,
                                impact = ?,
                                recommended_action = ?
                            WHERE alert_id = ?
                            """,
                            (
                                now_str,
                                new_count,
                                exist_sev.value,
                                new_state,
                                json.dumps(cand.evidence),
                                cand.description,
                                cand.impact,
                                cand.recommended_action,
                                alert_id,
                            ),
                        )

                    active_alerts.append(
                        Alert(
                            alert_id=alert_id,
                            rule_id=cand.rule_id,
                            component=cand.component,
                            source=cand.source,
                            resource_id=cand.resource_id,
                            severity=exist_sev,
                            state=AlertState(new_state),
                            description=cand.description,
                            impact=cand.impact,
                            recommended_action=cand.recommended_action,
                            evidence=cand.evidence,
                            first_seen=datetime.fromisoformat(exist["first_seen"]),
                            last_seen=datetime.fromisoformat(now_str),
                            occurrence_count=new_count,
                            acknowledged_at=datetime.fromisoformat(exist["acknowledged_at"]) if exist.get("acknowledged_at") else None,
                            acknowledged_by=exist.get("acknowledged_by"),
                        )
                    )
                else:
                    # New alert: Insert as ACTIVE
                    cursor.execute(
                        """
                        INSERT INTO alerts (
                            alert_id, rule_id, component, source, resource_id,
                            severity, state, description, impact, recommended_action,
                            evidence_json, first_seen, last_seen, occurrence_count,
                            resolution_timestamp, acknowledged_at, acknowledged_by
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            cand.alert_id,
                            cand.rule_id,
                            cand.component,
                            cand.source,
                            cand.resource_id,
                            cand.severity.value,
                            AlertState.ACTIVE.value,
                            cand.description,
                            cand.impact,
                            cand.recommended_action,
                            json.dumps(cand.evidence),
                            now_str,
                            now_str,
                            1,
                            None,
                            None,
                            None,
                        ),
                    )
                    cand.first_seen = datetime.fromisoformat(now_str)
                    cand.last_seen = datetime.fromisoformat(now_str)
                    cand.state = AlertState.ACTIVE
                    active_alerts.append(cand)

            # 3. Check for alerts in DB that are no longer firing in candidate set -> Auto-Resolve
            for alert_id, exist in all_rows.items():
                if exist["state"] != AlertState.RESOLVED.value and alert_id not in candidate_map:
                    cursor.execute(
                        """
                        UPDATE alerts SET
                            state = ?,
                            resolution_timestamp = ?,
                            last_seen = ?
                        WHERE alert_id = ?
                        """,
                        (AlertState.RESOLVED.value, now_str, now_str, alert_id),
                    )
                    resolved_alerts.append(
                        Alert(
                            alert_id=alert_id,
                            rule_id=exist["rule_id"],
                            component=exist["component"],
                            source=exist["source"],
                            resource_id=exist["resource_id"],
                            severity=SeverityLevel(exist["severity"]),
                            state=AlertState.RESOLVED,
                            description=exist["description"],
                            impact=exist["impact"],
                            recommended_action=exist["recommended_action"],
                            evidence=json.loads(exist["evidence_json"]),
                            first_seen=datetime.fromisoformat(exist["first_seen"]),
                            last_seen=datetime.fromisoformat(now_str),
                            occurrence_count=exist["occurrence_count"],
                            resolution_timestamp=datetime.fromisoformat(now_str),
                        )
                    )

            conn.commit()

        return active_alerts, resolved_alerts

    def acknowledge_alert(self, alert_id: str, operator: str = "operator") -> bool:
        """Acknowledge an active alert without resolving it."""
        now_str = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE alerts SET
                    state = ?,
                    acknowledged_at = ?,
                    acknowledged_by = ?
                WHERE alert_id = ? AND state = ?
                """,
                (AlertState.ACKNOWLEDGED.value, now_str, operator, alert_id, AlertState.ACTIVE.value),
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_all_alerts(self) -> List[Alert]:
        """Fetch all alerts across active, acknowledged, and resolved states."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM alerts ORDER BY last_seen DESC")
            rows = cursor.fetchall()
            return [self._row_to_alert(r) for r in rows]

    def save_snapshot(self, snapshot: MonitoringSnapshot) -> None:
        """Persist a point-in-time monitoring snapshot."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO snapshots (
                    snapshot_id, mode, captured_at, overall_status,
                    summary_json, observations_json, active_alerts_count, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot.snapshot_id,
                    snapshot.mode.value,
                    snapshot.captured_at.isoformat(),
                    snapshot.overall_status.value,
                    json.dumps(snapshot.summary.model_dump(mode="json")),
                    json.dumps([o.model_dump(mode="json") for o in snapshot.observations]),
                    len(snapshot.active_alerts),
                    json.dumps(snapshot.metadata),
                ),
            )
            conn.commit()

    def get_latest_snapshot(self) -> Optional[Dict[str, Any]]:
        """Retrieve most recently stored snapshot."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM snapshots ORDER BY captured_at DESC LIMIT 1")
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "snapshot_id": row["snapshot_id"],
                "mode": row["mode"],
                "captured_at": row["captured_at"],
                "overall_status": row["overall_status"],
                "summary": json.loads(row["summary_json"]),
                "observations": json.loads(row["observations_json"]),
                "active_alerts_count": row["active_alerts_count"],
                "metadata": json.loads(row["metadata_json"]),
            }

    @staticmethod
    def _row_to_alert(row: sqlite3.Row) -> Alert:
        d = dict(row)
        return Alert(
            alert_id=d["alert_id"],
            rule_id=d["rule_id"],
            component=d["component"],
            source=d["source"],
            resource_id=d["resource_id"],
            severity=SeverityLevel(d["severity"]),
            state=AlertState(d["state"]),
            description=d["description"],
            impact=d["impact"],
            recommended_action=d["recommended_action"],
            evidence=json.loads(d["evidence_json"]),
            first_seen=datetime.fromisoformat(d["first_seen"]),
            last_seen=datetime.fromisoformat(d["last_seen"]),
            occurrence_count=d["occurrence_count"],
            resolution_timestamp=datetime.fromisoformat(d["resolution_timestamp"]) if d.get("resolution_timestamp") else None,
            acknowledged_at=datetime.fromisoformat(d["acknowledged_at"]) if d.get("acknowledged_at") else None,
            acknowledged_by=d.get("acknowledged_by"),
        )


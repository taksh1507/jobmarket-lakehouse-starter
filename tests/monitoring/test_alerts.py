"""
tests/monitoring/test_alerts.py

Unit tests for alert deduplication, fingerprint stability, state transitions,
severity escalation, and operator acknowledgment in LocalMonitoringStore.
"""
from monitoring.models import Alert
from monitoring.severity import AlertState, SeverityLevel
from monitoring.storage.local_store import LocalMonitoringStore


def test_fingerprint_stability():
    """Verify Alert.generate_fingerprint is deterministic and does not include timestamps."""
    fp1 = Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_123")
    fp2 = Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_123")
    assert fp1 == fp2
    assert fp1.startswith("ALT-")

    # Different resource produces different fingerprint
    fp3 = Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_456")
    assert fp1 != fp3


def test_alert_deduplication_and_occurrence_increment(store: LocalMonitoringStore):
    """Verify repeated candidate alerts increment occurrence_count without creating new records."""
    alert1 = Alert(
        alert_id=Alert.generate_fingerprint("RULE_GOLD_NOT_COMMITTED", "gold", None, "gen_123"),
        rule_id="RULE_GOLD_NOT_COMMITTED",
        component="gold",
        resource_id="gen_123",
        severity=SeverityLevel.HIGH,
        state=AlertState.ACTIVE,
        description="Gold not committed",
        impact="Impact",
        recommended_action="Action",
    )

    # First sync
    active1, resolved1 = store.sync_alerts([alert1])
    assert len(active1) == 1
    assert active1[0].occurrence_count == 1
    assert len(resolved1) == 0

    # Second sync with identical alert
    active2, resolved2 = store.sync_alerts([alert1])
    assert len(active2) == 1
    assert active2[0].occurrence_count == 2
    assert len(resolved2) == 0

    # Verify database has exactly 1 record
    all_stored = store.get_all_alerts()
    assert len(all_stored) == 1
    assert all_stored[0].occurrence_count == 2


def test_alert_auto_resolution(store: LocalMonitoringStore):
    """Verify active alerts transition to RESOLVED when condition clears."""
    alert = Alert(
        alert_id=Alert.generate_fingerprint("RULE_GOLD_MART_MISSING", "gold", None, "mart1"),
        rule_id="RULE_GOLD_MART_MISSING",
        component="gold",
        resource_id="mart1",
        severity=SeverityLevel.CRITICAL,
        state=AlertState.ACTIVE,
        description="Missing mart",
        impact="Impact",
        recommended_action="Action",
    )

    # Fire alert
    store.sync_alerts([alert])
    assert len(store.get_all_alerts()) == 1
    assert store.get_all_alerts()[0].state == AlertState.ACTIVE

    # Next sync with condition resolved (empty candidate list)
    active, resolved = store.sync_alerts([])
    assert len(active) == 0
    assert len(resolved) == 1
    assert resolved[0].state == AlertState.RESOLVED
    assert resolved[0].resolution_timestamp is not None


def test_alert_operator_acknowledgment(store: LocalMonitoringStore):
    """Verify operator can acknowledge an active alert."""
    alert = Alert(
        alert_id=Alert.generate_fingerprint("RULE_S3_GROWTH_ANOMALY", "finops", None, "s3"),
        rule_id="RULE_S3_GROWTH_ANOMALY",
        component="finops",
        resource_id="s3",
        severity=SeverityLevel.MEDIUM,
        state=AlertState.ACTIVE,
        description="S3 growth",
        impact="Cost",
        recommended_action="Inspect",
    )

    store.sync_alerts([alert])
    ok = store.acknowledge_alert(alert.alert_id, operator="oncall-engineer")
    assert ok is True

    stored = store.get_all_alerts()[0]
    assert stored.state == AlertState.ACKNOWLEDGED
    assert stored.acknowledged_by == "oncall-engineer"
    assert stored.acknowledged_at is not None


def test_acknowledged_alert_escalates_on_higher_severity(store: LocalMonitoringStore):
    """Verify an acknowledged alert escalates back to ACTIVE if severity increases."""
    alert_med = Alert(
        alert_id=Alert.generate_fingerprint("RULE_API_READINESS_FAILURE", "api", None, "api"),
        rule_id="RULE_API_READINESS_FAILURE",
        component="api",
        resource_id="api",
        severity=SeverityLevel.MEDIUM,
        state=AlertState.ACTIVE,
        description="API degraded",
        impact="Slow response",
        recommended_action="Inspect",
    )
    store.sync_alerts([alert_med])
    store.acknowledge_alert(alert_med.alert_id, operator="admin")
    assert store.get_all_alerts()[0].state == AlertState.ACKNOWLEDGED

    # Candidate fires with escalated severity CRITICAL
    alert_crit = Alert(
        alert_id=alert_med.alert_id,
        rule_id="RULE_API_READINESS_FAILURE",
        component="api",
        resource_id="api",
        severity=SeverityLevel.CRITICAL,
        state=AlertState.ACTIVE,
        description="API completely down",
        impact="Total outage",
        recommended_action="Restart service",
    )
    active, _ = store.sync_alerts([alert_crit])
    assert active[0].state == AlertState.ACTIVE
    assert active[0].severity == SeverityLevel.CRITICAL


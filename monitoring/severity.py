"""
monitoring/severity.py

Core enumerations for check statuses, alert severities, alert lifecycle states,
and monitoring execution modes.
"""
from enum import Enum


class CheckStatus(str, Enum):
    """Normalized status of a monitoring check or observation."""
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class SeverityLevel(str, Enum):
    """Operational impact severity of an alert or finding."""
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertState(str, Enum):
    """Lifecycle state of an alert record in the local store."""
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    UNKNOWN = "UNKNOWN"


class MonitoringMode(str, Enum):
    """Execution mode defining network and cloud access boundaries."""
    OFFLINE = "offline"
    CLOUD_READONLY = "cloud-readonly"
    DEMO = "demo"


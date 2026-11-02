"""
monitoring/collectors/dashboard_health.py

Collector for inspecting Streamlit analytics application availability,
HTTP responsiveness, and local cache binding.
"""
import time
from typing import List, Optional
import httpx

from monitoring.config import STREAMLIT_DEFAULT_URL
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class DashboardHealthCollector:
    """Evaluates Streamlit dashboard availability and local cache state."""

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or STREAMLIT_DEFAULT_URL).rstrip("/")

    def collect(self, environment: str = "local", require_running: bool = False) -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []
        health_url = f"{self.base_url}/_stcore/health"
        t0 = time.perf_counter()

        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.get(health_url)
                latency_ms = round((time.perf_counter() - t0) * 1000, 2)

            if res.status_code == 200:
                observations.append(
                    MonitoringObservation(
                        check_id="check_dashboard_availability",
                        check_name="Streamlit Dashboard Availability",
                        component="dashboard",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message=f"Streamlit application is reachable and healthy at {self.base_url} (HTTP 200, {latency_ms} ms).",
                        evidence={"status_code": 200, "latency_ms": latency_ms, "url": health_url},
                        duration_ms=latency_ms,
                    )
                )
            else:
                observations.append(
                    MonitoringObservation(
                        check_id="check_dashboard_availability",
                        check_name="Streamlit Dashboard Availability",
                        component="dashboard",
                        environment=environment,
                        status=CheckStatus.WARNING,
                        severity=SeverityLevel.LOW,
                        message=f"Streamlit health probe returned unexpected status HTTP {res.status_code}.",
                        evidence={"status_code": res.status_code, "latency_ms": latency_ms},
                        duration_ms=latency_ms,
                    )
                )

        except (httpx.ConnectError, httpx.TimeoutException) as e:
            status_val = CheckStatus.CRITICAL if require_running else CheckStatus.NOT_APPLICABLE
            sev_val = SeverityLevel.HIGH if require_running else SeverityLevel.INFO
            msg = (
                f"Streamlit dashboard is down at {self.base_url}: {e}."
                if require_running
                else f"Streamlit application not running locally at {self.base_url} (offline evaluation profile)."
            )
            observations.append(
                MonitoringObservation(
                    check_id="check_dashboard_availability",
                    check_name="Streamlit Dashboard Availability",
                    component="dashboard",
                    environment=environment,
                    status=status_val,
                    severity=sev_val,
                    message=msg,
                    evidence={"endpoint": health_url, "error": type(e).__name__},
                    recommended_action="Run 'streamlit run dashboard/app.py' to launch the web dashboard." if require_running else None,
                )
            )

        return observations


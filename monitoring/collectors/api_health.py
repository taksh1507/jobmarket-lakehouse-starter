"""
monitoring/collectors/api_health.py

Collector for evaluating local FastAPI analytics API availability,
probe responses (/health/live, /health/ready), and response latency.
"""
import time
from typing import List, Optional
import httpx

from monitoring.config import (
    FASTAPI_DEFAULT_URL,
    FASTAPI_LATENCY_CRITICAL_MS,
    FASTAPI_LATENCY_WARNING_MS,
)
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class APIHealthCollector:
    """Probes local FastAPI endpoints and evaluates response times."""

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or FASTAPI_DEFAULT_URL).rstrip("/")

    def collect(self, environment: str = "local", require_running: bool = False) -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []

        # 1. Probe /health/live
        live_url = f"{self.base_url}/health/live"
        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=2.0) as client:
                res_live = client.get(live_url)
                live_latency_ms = round((time.perf_counter() - t0) * 1000, 2)

            is_our_api = False
            if res_live.status_code == 200:
                try:
                    payload = res_live.json()
                    is_our_api = (payload.get("service") == "jobmarket-lakehouse-api") or ("status" in payload)
                except Exception:
                    is_our_api = False

            if res_live.status_code == 200 and is_our_api:
                # Latency check
                if live_latency_ms > FASTAPI_LATENCY_CRITICAL_MS:
                    live_status = CheckStatus.CRITICAL
                    live_sev = SeverityLevel.HIGH
                elif live_latency_ms > FASTAPI_LATENCY_WARNING_MS:
                    live_status = CheckStatus.WARNING
                    live_sev = SeverityLevel.LOW
                else:
                    live_status = CheckStatus.HEALTHY
                    live_sev = SeverityLevel.INFO

                observations.append(
                    MonitoringObservation(
                        check_id="check_api_liveness",
                        check_name="FastAPI Liveness Probe (/health/live)",
                        component="api",
                        environment=environment,
                        status=live_status,
                        severity=live_sev,
                        message=f"FastAPI is LIVE (HTTP 200, latency: {live_latency_ms} ms).",
                        evidence={"status_code": 200, "latency_ms": live_latency_ms, "url": live_url},
                        duration_ms=live_latency_ms,
                    )
                )
            else:
                if not require_running:
                    # In offline mode where API is optional, non-matching host port responses are marked NOT_APPLICABLE
                    observations.append(
                        MonitoringObservation(
                            check_id="check_api_liveness",
                            check_name="FastAPI Liveness Probe (/health/live)",
                            component="api",
                            environment=environment,
                            status=CheckStatus.NOT_APPLICABLE,
                            severity=SeverityLevel.INFO,
                            message=f"FastAPI Lakehouse API not active on {self.base_url} (received HTTP {res_live.status_code} from host port; offline evaluation profile).",
                            evidence={"status_code": res_live.status_code, "latency_ms": live_latency_ms},
                            duration_ms=live_latency_ms,
                        )
                    )
                    return observations
                else:
                    observations.append(
                        MonitoringObservation(
                            check_id="check_api_liveness",
                            check_name="FastAPI Liveness Probe (/health/live)",
                            component="api",
                            environment=environment,
                            status=CheckStatus.CRITICAL,
                            severity=SeverityLevel.HIGH,
                            message=f"FastAPI /health/live returned unexpected status HTTP {res_live.status_code}.",
                            evidence={"status_code": res_live.status_code, "latency_ms": live_latency_ms},
                            duration_ms=live_latency_ms,
                        )
                    )

        except (httpx.ConnectError, httpx.TimeoutException) as e:
            # If API is intentionally stopped and not required running, report NOT_APPLICABLE / UNKNOWN
            status_val = CheckStatus.CRITICAL if require_running else CheckStatus.NOT_APPLICABLE
            sev_val = SeverityLevel.HIGH if require_running else SeverityLevel.INFO
            msg = (
                f"FastAPI application is unreachable at {self.base_url}: {e}."
                if require_running
                else f"FastAPI process not running locally at {self.base_url} (offline evaluation profile)."
            )
            observations.append(
                MonitoringObservation(
                    check_id="check_api_liveness",
                    check_name="FastAPI Liveness Probe (/health/live)",
                    component="api",
                    environment=environment,
                    status=status_val,
                    severity=sev_val,
                    message=msg,
                    evidence={"endpoint": live_url, "error": type(e).__name__},
                    recommended_action="Start the API server via 'uvicorn api.main:app --port 8000' if API serving is desired." if require_running else None,
                )
            )
            return observations

        # 2. Probe /health/ready
        ready_url = f"{self.base_url}/health/ready"
        t1 = time.perf_counter()
        try:
            with httpx.Client(timeout=3.0) as client:
                res_ready = client.get(ready_url)
                ready_latency_ms = round((time.perf_counter() - t1) * 1000, 2)

            if res_ready.status_code == 200:
                r_json = res_ready.json()
                observations.append(
                    MonitoringObservation(
                        check_id="check_api_readiness",
                        check_name="FastAPI Lakehouse Readiness Probe (/health/ready)",
                        component="api",
                        environment=environment,
                        status=CheckStatus.HEALTHY,
                        severity=SeverityLevel.INFO,
                        message=f"FastAPI Lakehouse datasets are READY (generation: {r_json.get('generation_id')}, validated: {r_json.get('datasets_validated')}/10).",
                        evidence=r_json,
                        generation_id=r_json.get("generation_id"),
                        duration_ms=ready_latency_ms,
                    )
                )
            elif res_ready.status_code == 503:
                observations.append(
                    MonitoringObservation(
                        check_id="check_api_readiness",
                        check_name="FastAPI Lakehouse Readiness Probe (/health/ready)",
                        component="api",
                        environment=environment,
                        status=CheckStatus.CRITICAL,
                        severity=SeverityLevel.HIGH,
                        message="FastAPI reports Lakehouse datasets are NOT READY (HTTP 503 Service Unavailable).",
                        evidence={"status_code": 503, "detail": res_ready.text},
                        duration_ms=ready_latency_ms,
                        recommended_action="Verify local Gold Parquet files and trigger DataService reload.",
                    )
                )
            else:
                observations.append(
                    MonitoringObservation(
                        check_id="check_api_readiness",
                        check_name="FastAPI Lakehouse Readiness Probe (/health/ready)",
                        component="api",
                        environment=environment,
                        status=CheckStatus.WARNING,
                        severity=SeverityLevel.MEDIUM,
                        message=f"FastAPI /health/ready returned status HTTP {res_ready.status_code}.",
                        evidence={"status_code": res_ready.status_code},
                        duration_ms=ready_latency_ms,
                    )
                )
        except Exception as e:
            observations.append(
                MonitoringObservation(
                    check_id="check_api_readiness",
                    check_name="FastAPI Lakehouse Readiness Probe (/health/ready)",
                    component="api",
                    environment=environment,
                    status=CheckStatus.WARNING,
                    severity=SeverityLevel.LOW,
                    message=f"Failed probing readiness: {e}",
                    evidence={"error": str(e)},
                )
            )

        return observations


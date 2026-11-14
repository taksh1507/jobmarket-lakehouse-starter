"""Web dashboard and persisted monitoring views; never runs collectors on GET."""
from datetime import date
import json
import sqlite3
from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query
from api.schemas.dashboard import DashboardResponse
from api.dependencies import get_data_bundle, verify_api_key
from api.services.dashboard_service import build_dashboard, select_bundle
from dashboard.data.loader import DataBundle
from monitoring.config import MONITORING_DB_PATH

def get_web_bundle(mode: Optional[Literal["demo", "local"]] = None) -> DataBundle:
    if mode is not None:
        return select_bundle(mode)
    return select_bundle(None, get_data_bundle())


router = APIRouter(prefix="/api/v1", tags=["Web Dashboard"], dependencies=[Depends(verify_api_key)])


@router.get("/sync/status")
def sync_status():
    """Persisted S3 sync status; read-only and independent of analytics readiness."""
    from dashboard.config import CACHE_DIR
    path = CACHE_DIR / "s3_refresh_status.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "NOT_STARTED", "last_success_at": None, "last_error": None}


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(mode: Optional[Literal["demo", "local"]] = None,
              start_date: Optional[date] = None, end_date: Optional[date] = None,
              currency: str = Query("USD", pattern="^[A-Z]{3}$"),
              active: DataBundle = Depends(get_web_bundle)):
    return build_dashboard(active, start_date, end_date, currency)


@router.get("/monitoring")
def monitoring():
    """Return persisted Stage 7 telemetry through a read-only SQLite connection.

    Only allowlisted presentation fields leave the backend; evidence and paths
    may contain operational secrets and are intentionally not returned.
    """
    empty = {"available": False, "snapshot": None, "alerts": [], "history": [], "platform_uptime": None, "api_p95_ms": None, "alerts_available": False}
    if not MONITORING_DB_PATH.exists():
        return empty
    try:
        with sqlite3.connect(f"file:{MONITORING_DB_PATH}?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM snapshots WHERE mode != 'demo' ORDER BY captured_at DESC LIMIT 1").fetchone()
            if row is None:
                return empty
            observations = json.loads(row["observations_json"])
            # Presentation names and IDs are safe; no free-form evidence or messages.
            safe_observations = [{k: ob.get(k) for k in ("check_id", "check_name", "component", "status", "severity", "observed_at", "duration_ms")} for ob in observations]
            latest_mode = conn.execute("SELECT mode FROM snapshots ORDER BY captured_at DESC LIMIT 1").fetchone()["mode"]
            # Legacy alert state is shared by all engine modes. A newer demo
            # run can overwrite it, so never present that state as real alerts.
            alerts_available = latest_mode != "demo"
            alerts = conn.execute("SELECT alert_id, rule_id, component, severity, state, first_seen, last_seen, occurrence_count FROM alerts ORDER BY last_seen DESC LIMIT 100").fetchall()
            history = conn.execute("SELECT snapshot_id, captured_at, overall_status FROM snapshots WHERE mode != 'demo' ORDER BY captured_at DESC LIMIT 30").fetchall()
            return {**empty, "available": True,
                    "snapshot": {"snapshot_id": row["snapshot_id"], "captured_at": row["captured_at"], "overall_status": row["overall_status"],
                                 "summary": json.loads(row["summary_json"]), "observations": safe_observations},
                    "alerts": [dict(a) for a in alerts] if alerts_available else [],
                    "alerts_available": alerts_available, "history": [dict(h) for h in history]}
    except sqlite3.Error:
        return empty


@router.get("/dashboard/records/{dataset}")
def dashboard_records(dataset: Literal["companies", "skills", "salaries", "locations", "sources", "quality"],
                      mode: Optional[Literal["demo", "local"]] = None,
                      search: Optional[str] = Query(None, max_length=100),
                      category: Optional[str] = Query(None, max_length=100),
                      currency: str = Query("USD", pattern="^[A-Z]{3}$"),
                      limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                      sort: Optional[str] = None, active: DataBundle = Depends(get_web_bundle)):
    from api.services.analytics_service import AnalyticsService
    bundle = active
    methods = {"companies": AnalyticsService.get_companies, "skills": AnalyticsService.get_skills,
               "salaries": AnalyticsService.get_salaries, "locations": AnalyticsService.get_locations,
               "sources": AnalyticsService.get_source_reliability, "quality": AnalyticsService.get_quality_trends}
    kwargs = {"limit": limit, "offset": offset, "sort": sort}
    if dataset in ("companies", "skills", "locations"):
        kwargs["search"] = search
    if dataset == "skills":
        kwargs["category"] = category
    if dataset == "salaries":
        kwargs["currency"] = currency
    items, total = methods[dataset](bundle, **kwargs)
    return {"data": items, "meta": {"total": total, "offset": offset, "limit": limit,
                                      "has_next": offset + limit < total, "data_mode": bundle.cache_mode}}


@router.get("/live/status")
def live_status():
    """Expose only presentation-safe provenance; never runs ingestion on GET."""
    from datetime import datetime, timezone
    from dashboard.config import CACHE_DIR
    from jobmarket.live.refresh import read_json
    body = read_json(CACHE_DIR / "live_status.json")
    if not body:
        return {"enabled": False, "state": "NOT_STARTED", "message": "The real-data refresh worker has not run.", "sources": []}
    safe = {key: body.get(key) for key in ("enabled", "state", "message", "last_attempt_at", "last_success_at",
              "next_attempt_at", "interval_seconds", "generation_id", "records", "coverage")}
    safe["sources"] = [{key: source.get(key) for key in ("source", "endpoint", "status", "http_status",
                "fetched_at", "provider_records", "processed_records", "sha256", "error", "additional_pages", "truncated")}
                for source in body.get("sources", [])]
    if safe.get("next_attempt_at") and (datetime.now(timezone.utc) - datetime.fromisoformat(safe["next_attempt_at"])).total_seconds() > 120:
        safe.update(state="WORKER_STALE", message="The refresh worker has missed its next scheduled attempt; restart it.")
    return safe

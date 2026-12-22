"""Read-only web dashboard projections over the existing validated Gold contracts."""
from dataclasses import replace
from datetime import date
from functools import lru_cache
from typing import Literal, Optional

import numpy as np
import pandas as pd
from fastapi import HTTPException
from dashboard.data.loader import DataBundle, load_dashboard_data
from dashboard.data.metrics import compute_freshness_status
from dashboard.data.validator import validate_gold_bundle
from api.services.analytics_service import AnalyticsService


def allocate(weights, total):
    """Largest-remainder allocation: integer totals reconcile exactly."""
    raw = np.asarray(weights, dtype=float)
    raw = raw / raw.sum() * total
    result = np.floor(raw).astype(int)
    order = np.argsort(-(raw - result), kind="stable")
    result[order[:total - int(result.sum())]] += 1
    return result


@lru_cache(maxsize=1)
def web_demo_bundle() -> DataBundle:
    # Reconcile the legacy illustrative marginals in a separate web fixture;
    # do not change the original fixtures or any real Gold data.
    bundle = load_dashboard_data("demo")
    ds = {k: v.copy(deep=True) for k, v in bundle.datasets.items()}
    total = int(ds["gold_source_posting_distribution"].total_postings.sum())
    remote = int(ds["gold_remote_vs_onsite"].query("workplace_type == 'REMOTE'").job_count.sum())
    for name in ("gold_daily_hiring_trends", "gold_company_hiring_volume"):
        df = ds[name]
        df["total_postings"] = allocate(df.total_postings, total)
        df["remote_postings_count"] = allocate(df.total_postings, remote)
        key = "remote_share_pct" if "daily" in name else "remote_pct"
        df[key] = (df.remote_postings_count / df.total_postings * 100).round(2)
        if "unique_companies_count" in df.columns:
            df["unique_companies_count"] = np.minimum(df.unique_companies_count, len(ds["gold_company_hiring_volume"]))
    locations = ds["gold_location_distribution"]
    remaining = total - int(locations.job_count.sum())
    if remaining > 0:
        ds["gold_location_distribution"] = pd.concat([locations, pd.DataFrame([{
            "location": "Undisclosed", "job_count": remaining, "pct_of_total": round(remaining / total * 100, 2)
        }])], ignore_index=True)
    manifest = {**bundle.manifest, "generation_id": "gold_gen_web_demo_v1"}
    return replace(bundle, datasets=ds, manifest=manifest, generation_id=manifest["generation_id"],
                   validation_report=validate_gold_bundle(ds, manifest))


def select_bundle(mode: Optional[Literal["demo", "local"]], active: Optional[DataBundle] = None) -> DataBundle:
    if mode == "demo" or (mode is None and active is not None and active.cache_mode == "demo"):
        return web_demo_bundle()
    if mode == "local":
        bundle = load_dashboard_data("local")
        if bundle.cache_mode == "demo" or not bundle.validation_report.is_valid:
            raise HTTPException(503, "Validated local Gold data is unavailable. Sync a committed generation or select Demo Data.")
        return bundle
    if active is None:
        raise HTTPException(503, "No validated generation is available. Select Demo Data or sync local Gold data.")
    return active


def latest_quality(trends: pd.DataFrame, distribution: pd.DataFrame) -> dict:
    """Latest evaluation of each source, weighted by its posting count."""
    result = {"evaluations": 0, "sources_passed": 0, "pass_rate": None,
              "missing_salary_pct": None, "missing_skills_pct": None}
    if trends.empty or "source" not in trends:
        return result
    latest = trends.sort_values("evaluation_date", kind="stable").groupby("source").tail(1)
    passed = int(latest.get("pass_threshold", pd.Series(dtype=bool)).eq(True).sum())
    result.update(evaluations=len(latest), sources_passed=passed,
                  pass_rate=round(100 * passed / len(latest), 1))
    weights = latest["source"].map(dict(zip(distribution.get("source", []), distribution.get("total_postings", []))))
    for column in ("missing_salary_pct", "missing_skills_pct"):
        known = latest[column].notna() & weights.gt(0) if column in latest else None
        if known is not None and known.any():
            result[column] = round(float((latest[column][known] * weights[known]).sum() / weights[known].sum()), 1)
    return result


def build_dashboard(bundle: DataBundle, start: Optional[date], end: Optional[date], currency: str):
    if start and end and start > end:
        raise HTTPException(422, "start_date cannot be after end_date")
    service = AnalyticsService
    trends, _ = service.get_hiring_trends(bundle, start, end, limit=3660)
    all_trends, _ = service.get_hiring_trends(bundle, limit=3660)
    trend_df = bundle.get("gold_daily_hiring_trends")
    dates = sorted(trend_df.posting_date.astype(str).tolist()) if not trend_df.empty else []
    def rows(method, **kwargs):
        return method(bundle, limit=100, **kwargs)[0]
    quality = rows(service.get_quality_trends)
    coverage = latest_quality(bundle.get("gold_data_quality_trends"),
                              bundle.get("gold_source_posting_distribution"))
    freshness, age, _ = compute_freshness_status(bundle.generation_timestamp)
    # Explicitly unavailable history stays null; generation marginals must not
    # be cross-filtered by dates or dimensions absent from their contracts.
    return {
        "generation_id": bundle.generation_id, "data_mode": bundle.cache_mode,
        "generated_at": bundle.generation_timestamp, "freshness_status": freshness,
        "freshness_age_hours": age,
        "period": {"start": dates[0] if dates else None, "end": dates[-1] if dates else None},
        "overview": service.get_overview(bundle), "trends": trends,
        "all_trends": all_trends,
        "companies": rows(service.get_companies), "skills": rows(service.get_skills),
        "salaries": rows(service.get_salaries, currency=currency),
        "currencies": sorted(bundle.get("gold_salary_benchmarks").get("currency", pd.Series(dtype=str)).dropna().unique().tolist()),
        "locations": rows(service.get_locations), "workplaces": rows(service.get_work_arrangements),
        "seniority": rows(service.get_seniority), "sources": rows(service.get_source_reliability),
        "distribution": rows(service.get_source_distribution), "quality": quality,
        "india": bundle.manifest.get("india"),
        "countries": bundle.manifest.get("countries"),
        "validation": {"is_valid": bundle.validation_report.is_valid,
                       "datasets": {name: {key: stats[key] for key in ("status", "row_count", "col_count")}
                                    for name, stats in bundle.validation_report.dataset_summaries.items()},
                       **coverage,
                       "records_validated": bundle.manifest.get("records_validated")},
        "limitations": ["Dates filter daily hiring only; other cards describe the full generation.",
                        "Company growth, active-job status, salary percentiles, skill combinations, source-by-day and historical uptime are not present in these Gold contracts."]
    }

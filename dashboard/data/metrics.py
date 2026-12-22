"""
dashboard/data/metrics.py

KPI Metrics Engine: Pure Python and Pandas analytical calculation functions.
Ensures zero-division safety, null handling, and mathematical consistency.
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple
import pandas as pd

from dashboard.config import AGING_THRESHOLD_HOURS, FRESH_THRESHOLD_HOURS


def compute_total_postings(datasets: Dict[str, pd.DataFrame]) -> int:
    """Calculate total job postings across operational sources."""
    if "gold_source_posting_distribution" in datasets:
        df = datasets["gold_source_posting_distribution"]
        if "total_postings" in df.columns and not df.empty:
            return int(df["total_postings"].sum())

    if "gold_company_hiring_volume" in datasets:
        df = datasets["gold_company_hiring_volume"]
        if "total_postings" in df.columns and not df.empty:
            return int(df["total_postings"].sum())

    return 0


def compute_unique_companies(datasets: Dict[str, pd.DataFrame]) -> int:
    """Calculate total unique hiring organizations."""
    if "gold_company_hiring_volume" in datasets:
        df = datasets["gold_company_hiring_volume"]
        if not df.empty and "company_name" in df.columns:
            return int(df["company_name"].nunique())
    return 0


def compute_unique_skills(datasets: Dict[str, pd.DataFrame]) -> int:
    """Calculate total unique skills in active demand taxonomy."""
    if "gold_skill_demand" in datasets:
        df = datasets["gold_skill_demand"]
        if not df.empty and "skill_name" in df.columns:
            return int(df["skill_name"].nunique())
    return 0


def compute_operational_sources_count(datasets: Dict[str, pd.DataFrame]) -> int:
    """Count number of active ingested API providers."""
    if "gold_source_posting_distribution" in datasets:
        df = datasets["gold_source_posting_distribution"]
        if not df.empty and "source" in df.columns:
            return int(df["source"].nunique())
    return 0


def compute_remote_percentage(datasets: Dict[str, pd.DataFrame]) -> float:
    """Calculate overall remote workplace adoption percentage."""
    if "gold_remote_vs_onsite" in datasets:
        df = datasets["gold_remote_vs_onsite"]
        if not df.empty and "workplace_type" in df.columns and "job_count" in df.columns:
            total_jobs = df["job_count"].sum()
            if total_jobs > 0:
                remote_rows = df[df["workplace_type"].str.upper() == "REMOTE"]
                remote_count = remote_rows["job_count"].sum() if not remote_rows.empty else 0
                return round(float(remote_count / total_jobs) * 100, 2)

    if "gold_company_hiring_volume" in datasets:
        df = datasets["gold_company_hiring_volume"]
        if not df.empty and "total_postings" in df.columns and "remote_postings_count" in df.columns:
            tot = df["total_postings"].sum()
            rem = df["remote_postings_count"].sum()
            if tot > 0:
                return round(float(rem / tot) * 100, 2)

    return 0.0


def compute_freshness_status(
    timestamp: Optional[datetime],
    now: Optional[datetime] = None
) -> Tuple[str, Optional[float], str]:
    """
    Evaluate dataset freshness against configurable thresholds.
    Returns:
        Tuple of (status_code, age_in_hours, human_readable_description)
        status_code in ['FRESH', 'AGING', 'STALE', 'UNKNOWN']
    """
    if timestamp is None:
        return "UNKNOWN", None, "Timestamp unavailable"

    current = now or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    delta = current - timestamp
    age_hours = round(max(0.0, delta.total_seconds() / 3600.0), 1)

    if age_hours <= FRESH_THRESHOLD_HOURS:
        status = "FRESH"
        desc = f"Fresh ({age_hours}h ago)"
    elif age_hours <= AGING_THRESHOLD_HOURS:
        status = "AGING"
        desc = f"Aging ({age_hours}h ago)"
    else:
        status = "STALE"
        desc = f"Stale ({age_hours}h ago)"

    return status, age_hours, desc


def compute_salary_benchmarks_summary(
    datasets: Dict[str, pd.DataFrame],
    currency: Optional[str] = None
) -> Dict[str, Any]:
    """Compute salary summary statistics while strictly preserving currency boundaries."""
    if "gold_salary_benchmarks" not in datasets:
        return {"sample_size": 0, "available": False}

    df = datasets["gold_salary_benchmarks"]
    if df.empty or "currency" not in df.columns:
        return {"sample_size": 0, "available": False}

    filtered = df
    if currency:
        filtered = df[df["currency"].str.upper() == currency.upper()]

    if filtered.empty:
        return {
            "sample_size": 0,
            "currency": currency or "ALL",
            "available": False,
        }

    total_samples = int(filtered["sample_size"].sum()) if "sample_size" in filtered.columns else 0
    avg_min = round(float(filtered["avg_salary_min"].mean()), 2) if "avg_salary_min" in filtered.columns else None
    avg_max = round(float(filtered["avg_salary_max"].mean()), 2) if "avg_salary_max" in filtered.columns else None
    median = round(float(filtered["median_salary"].median()), 2) if "median_salary" in filtered.columns else None

    return {
        "sample_size": total_samples,
        "currency": currency or (filtered["currency"].iloc[0] if filtered["currency"].nunique() == 1 else "MIXED"),
        "avg_min": avg_min,
        "avg_max": avg_max,
        "median": median,
        "available": True,
        "currencies_available": sorted(df["currency"].dropna().unique().tolist()),
    }


def compute_quality_score_summary(datasets: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Calculate pipeline data quality score summary."""
    unknown = {"score": None, "latest_score": None, "status": "UNKNOWN",
               "evaluations_count": 0, "is_healthy": None}
    if "gold_data_quality_trends" not in datasets:
        return unknown

    df = datasets["gold_data_quality_trends"]
    if df.empty or "quality_score" not in df.columns:
        return unknown
    df = df.dropna(subset=["quality_score"])
    if df.empty:
        return unknown

    latest_score = float(df["quality_score"].iloc[-1])
    avg_score = float(df["quality_score"].mean())
    evals = len(df)
    pass_rate = 100.0
    if "pass_threshold" in df.columns:
        passed = (df["pass_threshold"] == True).sum()
        pass_rate = round(float(passed / evals) * 100.0, 1)

    return {
        "latest_score": round(latest_score, 2),
        "average_score": round(avg_score, 2),
        "evaluations_count": evals,
        "pass_rate_pct": pass_rate,
        "is_healthy": latest_score >= 75.0,
    }


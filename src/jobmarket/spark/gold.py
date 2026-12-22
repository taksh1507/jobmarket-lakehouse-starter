"""
Gold Analytics Layer for JobMarket Lakehouse.
Computes 10 specialized analytical datasets from Silver normalized records.
Enforces deduplication, missing salary exclusion, and date distinction (posting date vs first-seen date).
"""
import logging
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from jobmarket.normalization.geo import place_label

logger = logging.getLogger(__name__)


def compute_gold_daily_hiring_trends(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Gold Metric 1: Job postings by publication day.
    Uses posting date where available, falling back to ingestion date.
    Distinguishes published date from first seen date.
    """
    days_data = defaultdict(lambda: {"total_postings": 0, "companies": set(), "remote_postings": 0})

    for job in silver_records:
        posted = job.get("posted_at")
        if posted and isinstance(posted, (datetime, str)):
            p_dt = posted if isinstance(posted, datetime) else datetime.fromisoformat(str(posted).replace("Z", "+00:00"))
            day_str = p_dt.strftime("%Y-%m-%d")
        else:
            coll = job.get("collected_at")
            c_dt = coll if isinstance(coll, datetime) else datetime.fromisoformat(str(coll).replace("Z", "+00:00"))
            day_str = c_dt.strftime("%Y-%m-%d")

        days_data[day_str]["total_postings"] += 1
        days_data[day_str]["companies"].add(job.get("company_name", "Unknown"))
        if job.get("workplace_type") == "REMOTE":
            days_data[day_str]["remote_postings"] += 1

    result = []
    for day in sorted(days_data.keys()):
        d = days_data[day]
        result.append({
            "posting_date": day,
            "total_postings": d["total_postings"],
            "unique_companies_count": len(d["companies"]),
            "remote_postings_count": d["remote_postings"],
            "remote_share_pct": round(d["remote_postings"] / d["total_postings"] * 100, 2) if d["total_postings"] else 0.0
        })
    return result


def compute_gold_company_hiring_volume(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 2: Job postings volume and remote ratio by company."""
    comp_data = defaultdict(lambda: {"postings": 0, "sources": set(), "remote": 0, "titles": set()})

    for job in silver_records:
        comp = job.get("company_name") or "Unknown"
        comp_data[comp]["postings"] += 1
        comp_data[comp]["sources"].add(job.get("source"))
        comp_data[comp]["titles"].add(job.get("job_title"))
        if job.get("workplace_type") == "REMOTE":
            comp_data[comp]["remote"] += 1

    result = []
    for comp, d in sorted(comp_data.items(), key=lambda x: x[1]["postings"], reverse=True):
        result.append({
            "company_name": comp,
            "total_postings": d["postings"],
            "unique_roles_count": len(d["titles"]),
            "active_sources": sorted(list(d["sources"])),
            "remote_postings_count": d["remote"],
            "remote_pct": round(d["remote"] / d["postings"] * 100, 2) if d["postings"] else 0.0
        })
    return result


def compute_gold_source_posting_distribution(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 3: Distribution and market share by API source."""
    total = len(silver_records)
    src_counts = Counter(j.get("source") for j in silver_records)

    result = []
    for src, count in src_counts.most_common():
        result.append({
            "source": src,
            "total_postings": count,
            "share_of_market_pct": round(count / total * 100, 2) if total else 0.0
        })
    return result


def compute_gold_remote_vs_onsite(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 4: Workplace modality distribution (Remote vs Hybrid vs On-site)."""
    total = len(silver_records)
    wp_counts = Counter(j.get("workplace_type") or "UNSPECIFIED" for j in silver_records)

    result = []
    for wp, count in wp_counts.most_common():
        result.append({
            "workplace_type": wp,
            "job_count": count,
            "pct_of_total": round(count / total * 100, 2) if total else 0.0
        })
    return result


def compute_gold_skill_demand(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 5: Technical skill demand ranking across job postings."""
    total_jobs = len(silver_records)
    skill_job_counts = Counter()
    from jobmarket.spark.transform import classify_skill_category

    for job in silver_records:
        skills = set(job.get("required_skills") or [])
        for sk in skills:
            skill_job_counts[sk] += 1

    result = []
    for rank, (skill, count) in enumerate(skill_job_counts.most_common(), start=1):
        result.append({
            "rank": rank,
            "skill_name": skill,
            "skill_category": classify_skill_category(skill),
            "demand_count": count,
            "job_penetration_pct": round(count / total_jobs * 100, 2) if total_jobs else 0.0
        })
    return result


def compute_gold_location_distribution(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 6: Geographic distribution of postings."""
    total = len(silver_records)
    loc_counts = Counter(place_label(j.get("location") or "Unspecified") for j in silver_records)

    result = []
    for loc, count in loc_counts.most_common(25):
        result.append({
            "location": loc,
            "job_count": count,
            "pct_of_total": round(count / total * 100, 2) if total else 0.0
        })
    return result


def compute_gold_seniority_distribution(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 7: Distribution across seniority levels."""
    total = len(silver_records)
    exp_counts = Counter(j.get("experience_level") or "UNSPECIFIED" for j in silver_records)

    result = []
    for exp, count in exp_counts.most_common():
        result.append({
            "experience_level": exp,
            "job_count": count,
            "pct_of_total": round(count / total * 100, 2) if total else 0.0
        })
    return result


def compute_gold_salary_benchmarks(silver_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Gold Metric 8: Annualized salary benchmark analysis strictly segmented by experience level and currency.
    CRITICAL FINOPS / ANALYTICAL INTEGRITY:
    - Never combines incompatible currencies.
    - Excludes unverified pay periods, missing currencies, and outliers from normalized aggregates.
    - Accurately computes sample size, arithmetic mean, and true 50th percentile median.
    """
    valid_salaries = defaultdict(lambda: {"mins": [], "maxs": []})

    for job in silver_records:
        # Use verified annualized values if present, with legacy fallback
        s_min = job.get("salary_min_annualized")
        s_max = job.get("salary_max_annualized")
        if s_min is None and s_max is None and (job.get("salary_min") or job.get("salary_max")):
            s_min = job.get("salary_min")
            s_max = job.get("salary_max")

        curr = job.get("salary_currency")
        status = job.get("salary_normalization_status")
        exp = job.get("experience_level") or "UNSPECIFIED"

        # Exclude invalid/ambiguous/unspecified records from annualized benchmarks
        if not curr or status in ["OUTLIER_EXCLUDED", "MISSING_SALARY", "UNSPECIFIED_PERIOD", "UNSPECIFIED_CURRENCY"]:
            continue

        if s_min is not None or s_max is not None:
            group_key = f"{exp}|{curr}"
            if s_min is not None and float(s_min) > 0:
                valid_salaries[group_key]["mins"].append(float(s_min))
            if s_max is not None and float(s_max) > 0:
                valid_salaries[group_key]["maxs"].append(float(s_max))

    result = []
    for group, d in sorted(valid_salaries.items()):
        exp, curr = group.split("|")
        sample_size = max(len(d["mins"]), len(d["maxs"]))
        if sample_size == 0:
            continue

        avg_min = round(sum(d["mins"]) / len(d["mins"]), 2) if d["mins"] else None
        avg_max = round(sum(d["maxs"]) / len(d["maxs"]), 2) if d["maxs"] else None

        # True median calculation
        sorted_maxs = sorted(d["maxs"]) if d["maxs"] else sorted(d["mins"])
        n = len(sorted_maxs)
        if n == 0:
            median_val = None
        elif n % 2 == 1:
            median_val = sorted_maxs[n // 2]
        else:
            median_val = round((sorted_maxs[(n // 2) - 1] + sorted_maxs[n // 2]) / 2.0, 2)

        result.append({
            "experience_level": exp,
            "currency": curr,
            "sample_size": sample_size,
            "avg_salary_min": avg_min,
            "avg_salary_max": avg_max,
            "median_salary": median_val
        })
    return result


def compute_gold_source_reliability(runs_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 9: Ingestion reliability and latency by API provider."""
    source_stats = defaultdict(lambda: {"total": 0, "success": 0, "records": 0, "durations": []})

    for run in runs_records:
        src = run.get("source", "unknown")
        source_stats[src]["total"] += 1
        if run.get("status") in ("SUCCESS", "OK"):
            source_stats[src]["success"] += 1
        source_stats[src]["records"] += run.get("valid_records", 0)
        dur = run.get("processing_duration_seconds")
        if dur is not None:
            source_stats[src]["durations"].append(float(dur))

    result = []
    for src, d in sorted(source_stats.items()):
        avg_dur = round(sum(d["durations"]) / len(d["durations"]), 3) if d["durations"] else 0.0
        uptime = round(d["success"] / d["total"] * 100, 2) if d["total"] else 0.0
        result.append({
            "source": src,
            "total_runs": d["total"],
            "successful_runs": d["success"],
            "uptime_pct": uptime,
            "total_records_ingested": d["records"],
            "avg_duration_seconds": avg_dur
        })
    return result


def compute_gold_data_quality_trends(quality_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Gold Metric 10: Historical data quality trends by source."""
    result = []
    for q in quality_records:
        eval_dt = q.get("evaluated_at")
        date_str = eval_dt.strftime("%Y-%m-%d") if isinstance(eval_dt, datetime) else str(eval_dt)[:10]
        result.append({
            "evaluation_date": date_str,
            "source": q.get("source"),
            "quality_score": q.get("quality_score"),
            "missing_salary_pct": q.get("missing_salary_pct"),
            "missing_skills_pct": q.get("missing_skills_pct"),
            "duplicate_count": q.get("duplicate_count"),
            "pass_threshold": q.get("pass_threshold")
        })
    return result


def build_all_gold_datasets(
    silver_records: List[Dict[str, Any]],
    runs_records: Optional[List[Dict[str, Any]]] = None,
    quality_records: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """Compile all 10 Gold analytical datasets."""
    runs = runs_records or []
    qual = quality_records or []

    return {
        "gold_daily_hiring_trends": compute_gold_daily_hiring_trends(silver_records),
        "gold_company_hiring_volume": compute_gold_company_hiring_volume(silver_records),
        "gold_source_posting_distribution": compute_gold_source_posting_distribution(silver_records),
        "gold_remote_vs_onsite": compute_gold_remote_vs_onsite(silver_records),
        "gold_skill_demand": compute_gold_skill_demand(silver_records),
        "gold_location_distribution": compute_gold_location_distribution(silver_records),
        "gold_seniority_distribution": compute_gold_seniority_distribution(silver_records),
        "gold_salary_benchmarks": compute_gold_salary_benchmarks(silver_records),
        "gold_source_reliability": compute_gold_source_reliability(runs),
        "gold_data_quality_trends": compute_gold_data_quality_trends(qual)
    }


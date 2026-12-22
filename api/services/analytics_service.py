"""
api/services/analytics_service.py

Pure analytics service layer transforming raw Gold DataBundle DataFrames into
validated, paginated, and sorted Pydantic model payloads.
"""
from datetime import date
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from api.exceptions import InvalidFilterException
from api.schemas.analytics import (
    CompanyVolumeItem,
    HiringTrendItem,
    LocationItem,
    OverviewData,
    QualityTrendItem,
    SalaryBenchmarkItem,
    SeniorityItem,
    SkillDemandItem,
    SourceDistributionItem,
    SourceReliabilityItem,
    WorkArrangementItem,
)
from dashboard.data.filters import (
    filter_company_volume,
    filter_daily_trends,
    filter_location_distribution,
    filter_salary_benchmarks,
    filter_skill_demand,
)
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import (
    compute_freshness_status,
    compute_operational_sources_count,
    compute_quality_score_summary,
    compute_remote_percentage,
    compute_total_postings,
    compute_unique_companies,
    compute_unique_skills,
)


def clean_row_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """Clean NaN, Inf, numpy scalars, and arrays from dictionary for Pydantic/JSON compliance."""
    def clean_value(value: Any) -> Any:
        if isinstance(value, np.ndarray):
            return clean_value(value.tolist())
        if isinstance(value, (list, tuple)):
            return [clean_value(item) for item in value]
        if isinstance(value, dict):
            return {key: clean_value(item) for key, item in value.items()}
        if value is None or pd.isna(value):
            return None
        if isinstance(value, (np.bool_, bool)):
            return bool(value)
        if isinstance(value, (np.floating, float)):
            return float(value) if np.isfinite(value) else None
        if isinstance(value, (np.integer, int)):
            return int(value)
        return value

    cleaned = {key: clean_value(value) for key, value in d.items()}

    # Add convenient aliases for percentages
    if "pct_of_total" in cleaned and "percentage" not in cleaned:
        cleaned["percentage"] = cleaned["pct_of_total"]
    if "share_of_market_pct" in cleaned and "percentage" not in cleaned:
        cleaned["percentage"] = cleaned["share_of_market_pct"]
    if "job_penetration_pct" in cleaned and "demand_pct" not in cleaned:
        cleaned["demand_pct"] = cleaned["job_penetration_pct"]

    return cleaned


def apply_sorting_and_pagination(
    df: pd.DataFrame,
    sort_field: Optional[str],
    allowed_sort_fields: Dict[str, str],
    default_sort_col: str,
    default_ascending: bool,
    secondary_tiebreaker_col: str,
    limit: int,
    offset: int,
) -> Tuple[List[Dict[str, Any]], int]:
    """Apply validated whitelisted sorting and deterministic pagination to DataFrame."""
    if df.empty:
        return [], 0

    working_df = df.copy()

    # Determine sorting
    sort_col = default_sort_col
    ascending = default_ascending

    if sort_field:
        clean_field = sort_field.strip()
        is_desc = clean_field.startswith("-")
        field_name = clean_field[1:] if is_desc else clean_field

        if field_name not in allowed_sort_fields:
            allowed_msg = ", ".join(sorted(allowed_sort_fields.keys()))
            raise InvalidFilterException(
                f"Invalid sort field '{field_name}'. Allowed sort fields: {allowed_msg}"
            )

        sort_col = allowed_sort_fields[field_name]
        ascending = not is_desc

    # Deterministic multi-column sort
    sort_cols = [sort_col]
    ascending_flags = [ascending]

    if secondary_tiebreaker_col and secondary_tiebreaker_col in working_df.columns and secondary_tiebreaker_col != sort_col:
        sort_cols.append(secondary_tiebreaker_col)
        ascending_flags.append(True)

    working_df = working_df.sort_values(by=sort_cols, ascending=ascending_flags)

    total_count = len(working_df)
    page_df = working_df.iloc[offset : offset + limit]

    rows = [clean_row_dict(r) for r in page_df.to_dict(orient="records")]
    return rows, total_count


class AnalyticsService:
    @staticmethod
    def get_overview(bundle: DataBundle) -> OverviewData:
        """Compute lakehouse-wide executive overview KPIs."""
        total_postings = compute_total_postings(bundle.datasets)
        unique_companies = compute_unique_companies(bundle.datasets)
        unique_skills = compute_unique_skills(bundle.datasets)
        sources_count = compute_operational_sources_count(bundle.datasets)
        remote_pct = compute_remote_percentage(bundle.datasets)
        quality_summary = compute_quality_score_summary(bundle.datasets)
        freshness_code, age_hours, _ = compute_freshness_status(bundle.generation_timestamp)

        top_skill = None
        if "gold_skill_demand" in bundle.datasets and not bundle.datasets["gold_skill_demand"].empty:
            df_s = bundle.datasets["gold_skill_demand"]
            if "demand_count" in df_s.columns and "skill_name" in df_s.columns:
                top_skill = str(df_s.sort_values(by="demand_count", ascending=False).iloc[0]["skill_name"])

        top_source = None
        if "gold_source_posting_distribution" in bundle.datasets and not bundle.datasets["gold_source_posting_distribution"].empty:
            df_src = bundle.datasets["gold_source_posting_distribution"]
            if "total_postings" in df_src.columns and "source" in df_src.columns:
                top_source = str(df_src.sort_values(by="total_postings", ascending=False).iloc[0]["source"])

        return OverviewData(
            total_postings=total_postings,
            unique_companies=unique_companies,
            unique_skills=unique_skills,
            operational_sources=sources_count,
            remote_percentage=remote_pct,
            quality_score=quality_summary.get("latest_score"),
            quality_status={True: "HEALTHY", False: "DEGRADED", None: "UNKNOWN"}[quality_summary.get("is_healthy")],
            freshness_status=freshness_code,
            freshness_age_hours=age_hours,
            top_in_demand_skill=top_skill,
            dominant_source=top_source,
        )

    @staticmethod
    def get_hiring_trends(
        bundle: DataBundle,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[HiringTrendItem], int]:
        df = bundle.get("gold_daily_hiring_trends")
        if start_date and end_date and start_date > end_date:
            raise InvalidFilterException("start_date cannot be after end_date.")

        filtered = filter_daily_trends(df, start_date=start_date, end_date=end_date)
        if not filtered.empty and "total_postings" in filtered.columns:
            filtered["rolling_avg"] = filtered["total_postings"].rolling(window=7, min_periods=1).mean().round(2)

        allowed_sorts = {
            "posting_date": "posting_date",
            "date": "posting_date",
            "total_postings": "total_postings",
            "postings": "total_postings",
        }
        rows, total = apply_sorting_and_pagination(
            filtered,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="posting_date",
            default_ascending=True,
            secondary_tiebreaker_col="posting_date",
            limit=limit,
            offset=offset,
        )
        return [HiringTrendItem(**r) for r in rows], total

    @staticmethod
    def get_companies(
        bundle: DataBundle,
        search: Optional[str] = None,
        min_postings: Optional[int] = None,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[CompanyVolumeItem], int]:
        df = bundle.get("gold_company_hiring_volume")
        filtered = filter_company_volume(df, search_term=search, min_postings=min_postings)

        allowed_sorts = {
            "total_postings": "total_postings",
            "postings": "total_postings",
            "company_name": "company_name",
            "company": "company_name",
            "remote_pct": "remote_pct",
        }
        rows, total = apply_sorting_and_pagination(
            filtered,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="total_postings",
            default_ascending=False,
            secondary_tiebreaker_col="company_name",
            limit=limit,
            offset=offset,
        )
        return [CompanyVolumeItem(**r) for r in rows], total

    @staticmethod
    def get_skills(
        bundle: DataBundle,
        search: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[SkillDemandItem], int]:
        df = bundle.get("gold_skill_demand")
        filtered = filter_skill_demand(df, search_term=search, category=category)

        allowed_sorts = {
            "demand_count": "demand_count",
            "demand": "demand_count",
            "skill_name": "skill_name",
            "name": "skill_name",
            "skill_category": "skill_category",
            "category": "skill_category",
            "rank": "rank",
            "job_penetration_pct": "job_penetration_pct",
            "demand_pct": "job_penetration_pct",
        }
        rows, total = apply_sorting_and_pagination(
            filtered,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="demand_count",
            default_ascending=False,
            secondary_tiebreaker_col="skill_name",
            limit=limit,
            offset=offset,
        )
        return [SkillDemandItem(**r) for r in rows], total

    @staticmethod
    def get_salaries(
        bundle: DataBundle,
        currency: Optional[str] = None,
        seniority: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[SalaryBenchmarkItem], int]:
        df = bundle.get("gold_salary_benchmarks")
        levels = [seniority] if seniority else None
        filtered = filter_salary_benchmarks(df, currency=currency, experience_levels=levels)

        allowed_sorts = {
            "avg_salary_max": "avg_salary_max",
            "max_salary": "avg_salary_max",
            "avg_salary_min": "avg_salary_min",
            "min_salary": "avg_salary_min",
            "median_salary": "median_salary",
            "median": "median_salary",
            "sample_size": "sample_size",
            "experience_level": "experience_level",
        }
        rows, total = apply_sorting_and_pagination(
            filtered,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="avg_salary_max",
            default_ascending=False,
            secondary_tiebreaker_col="experience_level",
            limit=limit,
            offset=offset,
        )
        return [SalaryBenchmarkItem(**r) for r in rows], total

    @staticmethod
    def get_locations(
        bundle: DataBundle,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[LocationItem], int]:
        df = bundle.get("gold_location_distribution")
        filtered = filter_location_distribution(df, search_term=search)

        allowed_sorts = {
            "job_count": "job_count",
            "count": "job_count",
            "location": "location",
            "pct_of_total": "pct_of_total",
            "percentage": "pct_of_total",
        }
        rows, total = apply_sorting_and_pagination(
            filtered,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="job_count",
            default_ascending=False,
            secondary_tiebreaker_col="location",
            limit=limit,
            offset=offset,
        )
        return [LocationItem(**r) for r in rows], total

    @staticmethod
    def get_work_arrangements(
        bundle: DataBundle,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[WorkArrangementItem], int]:
        df = bundle.get("gold_remote_vs_onsite")
        allowed_sorts = {
            "job_count": "job_count",
            "count": "job_count",
            "workplace_type": "workplace_type",
            "pct_of_total": "pct_of_total",
            "percentage": "pct_of_total",
        }
        rows, total = apply_sorting_and_pagination(
            df,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="job_count",
            default_ascending=False,
            secondary_tiebreaker_col="workplace_type",
            limit=limit,
            offset=offset,
        )
        return [WorkArrangementItem(**r) for r in rows], total

    @staticmethod
    def get_seniority(
        bundle: DataBundle,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[SeniorityItem], int]:
        df = bundle.get("gold_seniority_distribution")
        allowed_sorts = {
            "job_count": "job_count",
            "count": "job_count",
            "experience_level": "experience_level",
            "pct_of_total": "pct_of_total",
            "percentage": "pct_of_total",
        }
        rows, total = apply_sorting_and_pagination(
            df,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="job_count",
            default_ascending=False,
            secondary_tiebreaker_col="experience_level",
            limit=limit,
            offset=offset,
        )
        return [SeniorityItem(**r) for r in rows], total

    @staticmethod
    def get_source_distribution(
        bundle: DataBundle,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[SourceDistributionItem], int]:
        df = bundle.get("gold_source_posting_distribution")
        allowed_sorts = {
            "total_postings": "total_postings",
            "postings": "total_postings",
            "source": "source",
            "share_of_market_pct": "share_of_market_pct",
            "percentage": "share_of_market_pct",
        }
        rows, total = apply_sorting_and_pagination(
            df,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="total_postings",
            default_ascending=False,
            secondary_tiebreaker_col="source",
            limit=limit,
            offset=offset,
        )
        return [SourceDistributionItem(**r) for r in rows], total

    @staticmethod
    def get_source_reliability(
        bundle: DataBundle,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[SourceReliabilityItem], int]:
        df = bundle.get("gold_source_reliability")
        allowed_sorts = {
            "total_runs": "total_runs",
            "successful_runs": "successful_runs",
            "uptime_pct": "uptime_pct",
            "source": "source",
            "total_records_ingested": "total_records_ingested",
            "avg_duration_seconds": "avg_duration_seconds",
        }
        rows, total = apply_sorting_and_pagination(
            df,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="total_runs",
            default_ascending=False,
            secondary_tiebreaker_col="source",
            limit=limit,
            offset=offset,
        )
        return [SourceReliabilityItem(**r) for r in rows], total

    @staticmethod
    def get_quality_trends(
        bundle: DataBundle,
        limit: int = 20,
        offset: int = 0,
        sort: Optional[str] = None,
    ) -> Tuple[List[QualityTrendItem], int]:
        df = bundle.get("gold_data_quality_trends")
        allowed_sorts = {
            "evaluation_date": "evaluation_date",
            "date": "evaluation_date",
            "quality_score": "quality_score",
            "score": "quality_score",
            "source": "source",
            "duplicate_count": "duplicate_count",
            "missing_salary_pct": "missing_salary_pct",
            "missing_skills_pct": "missing_skills_pct",
        }
        rows, total = apply_sorting_and_pagination(
            df,
            sort_field=sort,
            allowed_sort_fields=allowed_sorts,
            default_sort_col="evaluation_date",
            default_ascending=False,
            secondary_tiebreaker_col="source",
            limit=limit,
            offset=offset,
        )
        return [QualityTrendItem(**r) for r in rows], total

"""
dashboard/data/filters.py

Contextual, page-specific filtering functions compatible with pre-aggregated Gold marts.
Prevents invalid cross-dimensional joins while empowering user exploration.
"""
from datetime import datetime, date
from typing import List, Optional
import pandas as pd


def filter_daily_trends(
    df: pd.DataFrame,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> pd.DataFrame:
    """Filter daily hiring trends by posting_date range."""
    if df.empty or "posting_date" not in df.columns:
        return df

    filtered = df.copy()
    try:
        filtered["_parsed_date"] = pd.to_datetime(filtered["posting_date"]).dt.date
        if start_date:
            filtered = filtered[filtered["_parsed_date"] >= start_date]
        if end_date:
            filtered = filtered[filtered["_parsed_date"] <= end_date]
        filtered = filtered.drop(columns=["_parsed_date"])
    except Exception:
        pass

    return filtered.sort_values(by="posting_date", ascending=True)


def filter_company_volume(
    df: pd.DataFrame,
    search_term: Optional[str] = None,
    top_n: Optional[int] = None,
    min_postings: Optional[int] = None
) -> pd.DataFrame:
    """Filter company hiring volume by keyword search and minimum postings."""
    if df.empty or "company_name" not in df.columns:
        return df

    filtered = df.copy()
    if search_term and search_term.strip():
        term = search_term.strip().lower()
        filtered = filtered[filtered["company_name"].str.lower().str.contains(term, na=False)]

    if min_postings and min_postings > 0:
        filtered = filtered[filtered["total_postings"] >= min_postings]

    filtered = filtered.sort_values(by="total_postings", ascending=False)
    if top_n and top_n > 0:
        filtered = filtered.head(top_n)

    return filtered


def filter_skill_demand(
    df: pd.DataFrame,
    category: Optional[str] = None,
    search_term: Optional[str] = None,
    top_n: Optional[int] = None
) -> pd.DataFrame:
    """Filter skill demand by category and keyword search."""
    if df.empty or "skill_name" not in df.columns:
        return df

    filtered = df.copy()
    if category and category.lower() != "all":
        filtered = filtered[filtered["skill_category"].str.lower() == category.lower()]

    if search_term and search_term.strip():
        term = search_term.strip().lower()
        filtered = filtered[filtered["skill_name"].str.lower().str.contains(term, na=False)]

    filtered = filtered.sort_values(by="demand_count", ascending=False)
    if top_n and top_n > 0:
        filtered = filtered.head(top_n)

    return filtered


def filter_salary_benchmarks(
    df: pd.DataFrame,
    currency: Optional[str] = None,
    experience_levels: Optional[List[str]] = None
) -> pd.DataFrame:
    """Filter salary benchmarks by currency and experience level."""
    if df.empty:
        return df

    filtered = df.copy()
    if currency and currency.upper() != "ALL" and "currency" in filtered.columns:
        filtered = filtered[filtered["currency"].str.upper() == currency.upper()]

    if experience_levels and "experience_level" in filtered.columns:
        norm_levels = [l.upper() for l in experience_levels]
        filtered = filtered[filtered["experience_level"].str.upper().isin(norm_levels)]

    return filtered.sort_values(by="avg_salary_max", ascending=False)


def filter_location_distribution(
    df: pd.DataFrame,
    search_term: Optional[str] = None,
    top_n: Optional[int] = None
) -> pd.DataFrame:
    """Filter geographic distribution by location name search."""
    if df.empty or "location" not in df.columns:
        return df

    filtered = df.copy()
    if search_term and search_term.strip():
        term = search_term.strip().lower()
        filtered = filtered[filtered["location"].str.lower().str.contains(term, na=False)]

    filtered = filtered.sort_values(by="job_count", ascending=False)
    if top_n and top_n > 0:
        filtered = filtered.head(top_n)

    return filtered


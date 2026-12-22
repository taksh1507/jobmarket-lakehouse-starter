"""
Salary Normalization & Compensation Analytics Engine for JobMarket Lakehouse.
Provides strict multi-currency handling, pay period annualization, and data quality auditing.
"""
from enum import Enum
import logging
import re
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

# Standard annualization multipliers based on full-time employment
# 40 hours/week * 52 weeks = 2,080 hours/year
FULL_TIME_ANNUAL_HOURS = 2080.0
# 5 days/week * 52 weeks = 260 days/year
FULL_TIME_ANNUAL_DAYS = 260.0
ANNUAL_WEEKS = 52.0
ANNUAL_MONTHS = 12.0

# Plausible bounds for annual full-time compensation in major currencies (USD, EUR, GBP, CAD)
MIN_PLAUSIBLE_ANNUAL_SALARY = 10000.0
MAX_PLAUSIBLE_ANNUAL_SALARY = 2500000.0


class SalaryPeriod(str, Enum):
    ANNUAL = "ANNUAL"
    MONTHLY = "MONTHLY"
    WEEKLY = "WEEKLY"
    DAILY = "DAILY"
    HOURLY = "HOURLY"
    UNSPECIFIED = "UNSPECIFIED"


class SalaryNormalizationStatus(str, Enum):
    VERIFIED_ANNUAL = "VERIFIED_ANNUAL"
    ANNUALIZED_FROM_MONTHLY = "ANNUALIZED_FROM_MONTHLY"
    ANNUALIZED_FROM_HOURLY = "ANNUALIZED_FROM_HOURLY"
    ANNUALIZED_FROM_WEEKLY = "ANNUALIZED_FROM_WEEKLY"
    ANNUALIZED_FROM_DAILY = "ANNUALIZED_FROM_DAILY"
    UNSPECIFIED_PERIOD = "UNSPECIFIED_PERIOD"
    UNSPECIFIED_CURRENCY = "UNSPECIFIED_CURRENCY"
    OUTLIER_EXCLUDED = "OUTLIER_EXCLUDED"
    MISSING_SALARY = "MISSING_SALARY"


def detect_salary_period(
    raw_period: Optional[str] = None,
    text: Optional[str] = None,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None
) -> SalaryPeriod:
    """Detect compensation pay period from provider metadata, text cues, or value ranges."""
    # 1. Check explicit raw period string from provider
    if raw_period:
        p_clean = str(raw_period).strip().lower()
        if any(h in p_clean for h in ["hour", "hr"]):
            return SalaryPeriod.HOURLY
        if any(m in p_clean for m in ["month", "mo"]):
            return SalaryPeriod.MONTHLY
        if any(w in p_clean for w in ["week", "wk"]):
            return SalaryPeriod.WEEKLY
        if any(d in p_clean for d in ["day", "daily", "diem"]):
            return SalaryPeriod.DAILY
        if any(y in p_clean for y in ["year", "yr", "annual"]):
            return SalaryPeriod.ANNUAL

    # 2. Check context text if provided
    if text:
        t_clean = text.lower()
        if re.search(r"(?:\bper\s+hour|\bhourly|/\s*hr\b|/\s*hour\b)", t_clean):
            return SalaryPeriod.HOURLY
        if re.search(r"(?:\bper\s+month|\bmonthly|/\s*mo\b|/\s*month\b)", t_clean):
            return SalaryPeriod.MONTHLY
        if re.search(r"(?:\bper\s+week|\bweekly|/\s*wk\b|/\s*week\b)", t_clean):
            return SalaryPeriod.WEEKLY
        if re.search(r"(?:\bper\s+day|\bdaily|/\s*day\b)", t_clean):
            return SalaryPeriod.DAILY
        if re.search(r"(?:\bper\s+year|\bannually|\bannual|/\s*yr\b|/\s*year\b)", t_clean):
            return SalaryPeriod.ANNUAL

    # 3. Value-based heuristic inference (with strict boundary safety)
    high_val = max_val if max_val is not None else min_val
    if high_val is not None:
        if 5.0 <= high_val <= 300.0:
            # High probability of hourly rate
            return SalaryPeriod.HOURLY
        if high_val >= 20000.0:
            # High probability of annual salary
            return SalaryPeriod.ANNUAL

    return SalaryPeriod.UNSPECIFIED


def normalize_salary(
    min_val: Optional[float],
    max_val: Optional[float],
    currency: Optional[str],
    period: Optional[str] = None,
    context_text: Optional[str] = None
) -> Dict[str, Any]:
    """
    Normalize salary compensation with explicit period annualization and validation.
    
    Preserves original numbers and currencies untouched.
    Computes annualized figures strictly when the period is confirmed.
    Excludes ambiguous or unverified periods from normalized aggregates.
    """
    # Filter out non-numeric or negative inputs
    s_min_orig = float(min_val) if min_val is not None and float(min_val) > 0 else None
    s_max_orig = float(max_val) if max_val is not None and float(max_val) > 0 else None

    # Fix reversed ranges
    if s_min_orig is not None and s_max_orig is not None and s_min_orig > s_max_orig:
        s_min_orig, s_max_orig = s_max_orig, s_min_orig

    # If both are None, report missing salary
    if s_min_orig is None and s_max_orig is None:
        return {
            "salary_min_original": None,
            "salary_max_original": None,
            "salary_currency": currency,
            "salary_period": SalaryPeriod.UNSPECIFIED.value,
            "salary_min_annualized": None,
            "salary_max_annualized": None,
            "salary_normalization_status": SalaryNormalizationStatus.MISSING_SALARY.value
        }

    # Detect period
    sal_period = detect_salary_period(
        raw_period=period,
        text=context_text,
        min_val=s_min_orig,
        max_val=s_max_orig
    )

    # Validate currency presence (never invent or assume USD)
    if not currency:
        return {
            "salary_min_original": s_min_orig,
            "salary_max_original": s_max_orig,
            "salary_currency": None,
            "salary_period": sal_period.value,
            "salary_min_annualized": None,
            "salary_max_annualized": None,
            "salary_normalization_status": SalaryNormalizationStatus.UNSPECIFIED_CURRENCY.value
        }

    # Annualize based on confirmed period
    min_ann = None
    max_ann = None
    status = SalaryNormalizationStatus.UNSPECIFIED_PERIOD

    if sal_period == SalaryPeriod.ANNUAL:
        min_ann = s_min_orig
        max_ann = s_max_orig
        status = SalaryNormalizationStatus.VERIFIED_ANNUAL
    elif sal_period == SalaryPeriod.HOURLY:
        min_ann = round(s_min_orig * FULL_TIME_ANNUAL_HOURS, 2) if s_min_orig else None
        max_ann = round(s_max_orig * FULL_TIME_ANNUAL_HOURS, 2) if s_max_orig else None
        status = SalaryNormalizationStatus.ANNUALIZED_FROM_HOURLY
    elif sal_period == SalaryPeriod.MONTHLY:
        min_ann = round(s_min_orig * ANNUAL_MONTHS, 2) if s_min_orig else None
        max_ann = round(s_max_orig * ANNUAL_MONTHS, 2) if s_max_orig else None
        status = SalaryNormalizationStatus.ANNUALIZED_FROM_MONTHLY
    elif sal_period == SalaryPeriod.WEEKLY:
        min_ann = round(s_min_orig * ANNUAL_WEEKS, 2) if s_min_orig else None
        max_ann = round(s_max_orig * ANNUAL_WEEKS, 2) if s_max_orig else None
        status = SalaryNormalizationStatus.ANNUALIZED_FROM_WEEKLY
    elif sal_period == SalaryPeriod.DAILY:
        min_ann = round(s_min_orig * FULL_TIME_ANNUAL_DAYS, 2) if s_min_orig else None
        max_ann = round(s_max_orig * FULL_TIME_ANNUAL_DAYS, 2) if s_max_orig else None
        status = SalaryNormalizationStatus.ANNUALIZED_FROM_DAILY
    else:
        # Ambiguous period: preserve original values for audit, but leave annualized as None
        status = SalaryNormalizationStatus.UNSPECIFIED_PERIOD

    # Outlier filter on annualized numbers
    check_val = max_ann if max_ann is not None else min_ann
    if check_val is not None:
        # Rupee figures are roughly 80 times larger than dollar ones
        scale = 80 if currency == "INR" else 1
        if check_val < MIN_PLAUSIBLE_ANNUAL_SALARY * scale / (8 if scale > 1 else 1) \
                or check_val > MAX_PLAUSIBLE_ANNUAL_SALARY * scale:
            return {
                "salary_min_original": s_min_orig,
                "salary_max_original": s_max_orig,
                "salary_currency": currency,
                "salary_period": sal_period.value,
                "salary_min_annualized": None,
                "salary_max_annualized": None,
                "salary_normalization_status": SalaryNormalizationStatus.OUTLIER_EXCLUDED.value
            }

    return {
        "salary_min_original": s_min_orig,
        "salary_max_original": s_max_orig,
        "salary_currency": currency,
        "salary_period": sal_period.value,
        "salary_min_annualized": min_ann,
        "salary_max_annualized": max_ann,
        "salary_normalization_status": status.value
    }

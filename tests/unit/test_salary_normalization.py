"""Unit tests for Stage 3.1 Salary Normalization & Multi-Currency Engine."""
import pytest
from jobmarket.normalization.salary import (
    SalaryPeriod,
    SalaryNormalizationStatus,
    detect_salary_period,
    normalize_salary,
)


def test_detect_salary_period_explicit():
    assert detect_salary_period(raw_period="hourly") == SalaryPeriod.HOURLY
    assert detect_salary_period(raw_period="per hour") == SalaryPeriod.HOURLY
    assert detect_salary_period(raw_period="monthly") == SalaryPeriod.MONTHLY
    assert detect_salary_period(raw_period="per month") == SalaryPeriod.MONTHLY
    assert detect_salary_period(raw_period="annual") == SalaryPeriod.ANNUAL
    assert detect_salary_period(raw_period="year") == SalaryPeriod.ANNUAL
    assert detect_salary_period(raw_period="daily") == SalaryPeriod.DAILY
    assert detect_salary_period(raw_period="weekly") == SalaryPeriod.WEEKLY
    assert detect_salary_period(raw_period="unknown_str") == SalaryPeriod.UNSPECIFIED
    assert detect_salary_period(raw_period=None) == SalaryPeriod.UNSPECIFIED


def test_detect_salary_period_from_text():
    assert detect_salary_period(text="$50 - $75 / hr") == SalaryPeriod.HOURLY
    assert detect_salary_period(text="$3.5k - $5k / month") == SalaryPeriod.MONTHLY
    assert detect_salary_period(text="$120k - $150k per year") == SalaryPeriod.ANNUAL
    assert detect_salary_period(text="$400/day") == SalaryPeriod.DAILY
    assert detect_salary_period(text="Competitive salary package") == SalaryPeriod.UNSPECIFIED


def test_normalize_salary_hourly():
    res = normalize_salary(
        min_val=50.0,
        max_val=75.0,
        currency="USD",
        period="hourly",
    )
    # 50 * 2080 = 104,000; 75 * 2080 = 156,000
    assert res["salary_period"] == SalaryPeriod.HOURLY.value
    assert res["salary_min_annualized"] == 104000.0
    assert res["salary_max_annualized"] == 156000.0
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.ANNUALIZED_FROM_HOURLY.value
    assert res["salary_currency"] == "USD"
    assert res["salary_min_original"] == 50.0
    assert res["salary_max_original"] == 75.0


def test_normalize_salary_monthly():
    res = normalize_salary(
        min_val=5000.0,
        max_val=8000.0,
        currency="EUR",
        period="monthly",
    )
    # 5000 * 12 = 60,000; 8000 * 12 = 96,000
    assert res["salary_period"] == SalaryPeriod.MONTHLY.value
    assert res["salary_min_annualized"] == 60000.0
    assert res["salary_max_annualized"] == 96000.0
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.ANNUALIZED_FROM_MONTHLY.value
    assert res["salary_currency"] == "EUR"
    assert res["salary_min_original"] == 5000.0
    assert res["salary_max_original"] == 8000.0


def test_normalize_salary_annual():
    res = normalize_salary(
        min_val=120000.0,
        max_val=150000.0,
        currency="USD",
        period="year",
    )
    assert res["salary_period"] == SalaryPeriod.ANNUAL.value
    assert res["salary_min_annualized"] == 120000.0
    assert res["salary_max_annualized"] == 150000.0
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.VERIFIED_ANNUAL.value


def test_normalize_salary_inferred_annual():
    # If no period is passed but values are in normal annual range ($80k-$100k)
    res = normalize_salary(
        min_val=80000.0,
        max_val=100000.0,
        currency="USD",
        period=None,
    )
    assert res["salary_period"] == SalaryPeriod.ANNUAL.value
    assert res["salary_min_annualized"] == 80000.0
    assert res["salary_max_annualized"] == 100000.0
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.VERIFIED_ANNUAL.value


def test_normalize_salary_missing_currency():
    res = normalize_salary(
        min_val=120000.0,
        max_val=150000.0,
        currency=None,
        period="year",
    )
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.UNSPECIFIED_CURRENCY.value
    assert res["salary_min_annualized"] is None
    assert res["salary_max_annualized"] is None
    assert res["salary_min_original"] == 120000.0


def test_normalize_salary_outlier_low():
    # An hourly wage of $1/hr = $2,080/yr is below the $10,000 floor
    res = normalize_salary(
        min_val=1.0,
        max_val=2.0,
        currency="USD",
        period="hourly",
    )
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.OUTLIER_EXCLUDED.value
    assert res["salary_min_annualized"] is None


def test_normalize_salary_outlier_high():
    # $5M/yr is above $2.5M ceiling
    res = normalize_salary(
        min_val=5000000.0,
        max_val=6000000.0,
        currency="USD",
        period="year",
    )
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.OUTLIER_EXCLUDED.value
    assert res["salary_min_annualized"] is None


def test_normalize_salary_unspecified_ambiguous():
    # Ambiguous value (e.g., 500) with no period
    res = normalize_salary(
        min_val=500.0,
        max_val=800.0,
        currency="USD",
        period=None,
    )
    assert res["salary_normalization_status"] == SalaryNormalizationStatus.UNSPECIFIED_PERIOD.value
    assert res["salary_min_annualized"] is None

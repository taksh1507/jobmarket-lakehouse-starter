"""Pay stated in text is read correctly, and coverage describes every source."""
import pandas as pd
import pytest

from api.services.dashboard_service import latest_quality
from jobmarket.normalization.currency import extract_pay_range
from jobmarket.spark.transform import transform_single_raw_job


@pytest.mark.parametrize("text,expected", [
    ("Annual Base Pay Hiring Range $168,000 — $203,000 USD", (168000, 203000, "USD", None)),
    ("The salary range is €63,000 to €73,000 gross", (63000, 73000, "EUR", None)),
    ("France Annual Pay Range €25.000 — €25.000 EUR", (25000, 25000, "EUR", None)),
    ("Compensation: CA$120k - 150k", (120000, 150000, "CAD", None)),
    ("Pay: $14 - $20/hour", (14, 20, "USD", "hourly")),
    ("Annual salary range $1,764,000 - $2,196,000 MXN", (1764000, 2196000, "MXN", None)),
])
def test_stated_ranges(text, expected):
    assert extract_pay_range(text) == expected


@pytest.mark.parametrize("text", [
    "We grew revenue from $10,000 to $90,000 last quarter.",
    "Our customers' pay volume is $100 - $200 million.",
    "Salary is competitive. We have 3 - 5 offices.",
])
def test_other_figures_are_not_pay(text):
    assert extract_pay_range(text)[0] is None


def test_unrelated_word_monthly_does_not_multiply_an_annual_salary():
    record, _ = transform_single_raw_job(
        {"id": 1, "title": "Payments Analyst", "salary": "$75k - $95k",
         "description": "You will run our monthly close."}, "remotive", "r")
    assert (record["salary_min"], record["salary_max"]) == (75000, 95000)


def test_greenhouse_pay_in_description_is_captured():
    record, _ = transform_single_raw_job(
        {"id": 1, "title": "Engineer", "content": "&lt;p&gt;Pay Range&lt;/p&gt;&lt;p&gt;$168,000 - $203,000 USD&lt;/p&gt;"},
        "greenhouse", "r")
    assert (record["salary_min"], record["salary_max"], record["salary_currency"]) == (168000, 203000, "USD")


def test_missing_salary_is_weighted_across_sources_not_taken_from_one():
    trends = pd.DataFrame({"evaluation_date": ["2026-12-21", "2026-12-22", "2026-12-22"],
                           "source": ["a", "a", "b"], "pass_threshold": [False, True, True],
                           "missing_salary_pct": [0.0, 100.0, 50.0], "missing_skills_pct": [0.0, 0.0, 10.0]})
    result = latest_quality(trends, pd.DataFrame({"source": ["a", "b"], "total_postings": [10, 30]}))
    assert result["missing_salary_pct"] == 62.5
    assert (result["sources_passed"], result["evaluations"]) == (2, 2)

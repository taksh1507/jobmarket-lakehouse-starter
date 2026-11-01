"""Unit tests for normalization and extraction functions."""
from datetime import datetime, timezone
from jobmarket.normalization.currency import parse_currency, parse_salary_range
from jobmarket.normalization.normalizer import (
    clean_html_text,
    infer_experience_level,
    normalize_employment_type,
    normalize_workplace_type,
    parse_iso_datetime,
)
from jobmarket.normalization.skills import extract_skills


def test_clean_html_text():
    raw_html = "<p>Join our <strong>Data &amp; AI</strong> team!<br>We use <em>Python</em>.</p>"
    cleaned = clean_html_text(raw_html)
    assert cleaned == "Join our Data & AI team! We use Python."
    assert clean_html_text(None) is None
    assert clean_html_text("") is None


def test_currency_parsing():
    assert parse_currency("$") == "USD"
    assert parse_currency("€") == "EUR"
    assert parse_currency("£") == "GBP"
    assert parse_currency("USD") == "USD"
    assert parse_currency("EUR") == "EUR"
    assert parse_currency("CAD$") == "CAD"
    assert parse_currency(None) is None


def test_salary_range_parsing():
    s_min, s_max, curr = parse_salary_range("$120,000 - $160,000 USD")
    assert s_min == 120000.0
    assert s_max == 160000.0
    assert curr == "USD"

    s_min2, s_max2, curr2 = parse_salary_range("€80k - €100k")
    assert s_min2 == 80000.0
    assert s_max2 == 100000.0
    assert curr2 == "EUR"

    assert parse_salary_range(None) == (None, None, None)


def test_workplace_type_normalization():
    wp, inf = normalize_workplace_type("Remote, United States")
    assert wp == "REMOTE"
    assert inf is False

    wp, inf = normalize_workplace_type("San Francisco, CA (Hybrid)")
    assert wp == "HYBRID"
    assert inf is False

    wp, inf = normalize_workplace_type("New York Office, On-site")
    assert wp == "ON_SITE"
    assert inf is False

    wp, inf = normalize_workplace_type(None, is_remote=True)
    assert wp == "REMOTE"
    assert inf is False

    wp, inf = normalize_workplace_type("Downtown Branch")
    assert wp == "UNSPECIFIED"
    assert inf is True


def test_employment_type_normalization():
    et, inf = normalize_employment_type("Full-Time")
    assert et == "FULL_TIME"
    assert inf is False

    et, inf = normalize_employment_type("contractor")
    assert et == "CONTRACT"
    assert inf is False

    et, inf = normalize_employment_type("internship")
    assert et == "INTERNSHIP"
    assert inf is False


def test_experience_level_inference():
    lvl, inf = infer_experience_level("Senior Data Engineer")
    assert lvl == "SENIOR"
    assert inf is True

    lvl, inf = infer_experience_level("Lead Cloud Architect")
    assert lvl == "LEAD"
    assert inf is True

    lvl, inf = infer_experience_level("Junior Analytics Specialist")
    assert lvl == "ENTRY"
    assert inf is True

    lvl, inf = infer_experience_level("Data Engineer")
    assert lvl is None
    assert inf is False


def test_skills_extraction():
    text = "We require strong experience with Python, PySpark, AWS, Docker, and Apache Iceberg."
    skills = extract_skills(text)
    assert "Python" in skills
    assert "PySpark" in skills
    assert "AWS" in skills
    assert "Docker" in skills
    assert "Apache Iceberg" in skills
    assert "Java" not in skills


def test_datetime_parsing():
    dt = parse_iso_datetime("2026-10-15T12:00:00Z")
    assert dt == datetime(2026, 10, 15, 12, 0, 0, tzinfo=timezone.utc)

    # Epoch milliseconds
    dt_epoch = parse_iso_datetime(1729000000000)
    assert dt_epoch.tzinfo == timezone.utc

    # Standard date string
    dt_date = parse_iso_datetime("2026-10-20")
    assert dt_date.year == 2026
    assert dt_date.month == 10
    assert dt_date.day == 20


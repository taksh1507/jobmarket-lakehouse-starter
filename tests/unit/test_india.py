"""India openings come first, keep their city, and rupee salaries are read."""
import httpx
import pytest

from jobmarket.adapters.registry import registry
from jobmarket.ingestion.collector import fetch_board
from jobmarket.normalization.currency import extract_pay_range
from jobmarket.normalization.geo import country_counts, india_summary, is_india, is_india_job, place_label
from jobmarket.spark.transform import transform_single_raw_job


def test_india_locations():
    assert is_india("Bangalore") and is_india("Remote - India") and not is_india("Indianapolis, Indiana")


@pytest.mark.asyncio
async def test_cap_keeps_india_openings_first():
    jobs = [{"id": i, "location": {"name": "New York"}} for i in range(5)]
    jobs.append({"id": "in", "location": {"name": "Pune"}})
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"jobs": jobs}))
    async with httpx.AsyncClient(transport=transport) as client:
        kept, _, _ = await fetch_board(registry.get("greenhouse"), client, board="x", limit=2, prefer=is_india_job)
    assert [j["id"] for j in kept] == ["in", 0]


@pytest.mark.parametrize("text,expected", [
    ("CTC: 12-18 LPA", (1200000, 1800000)),
    ("Salary ₹12 lakh to ₹30 lakh per annum", (1200000, 3000000)),
    ("Compensation INR 12,00,000 - 18,00,000", (1200000, 1800000)),
])
def test_rupee_ranges(text, expected):
    low, high, currency, _ = extract_pay_range(text)
    assert (low, high, currency) == (*expected, "INR")


def test_user_counts_in_lakhs_are_not_salary():
    assert extract_pay_range("We serve 5 to 10 lakh merchants.")[0] is None


def test_record_gets_country_salary_and_summary():
    record, _ = transform_single_raw_job(
        {"guid": "g", "title": "Engineer", "companyName": "Acme", "locationRestrictions": ["India"],
         "description": "Salary: 30-40 LPA"}, "himalayas", "r")
    assert (record["country"], record["salary_max"]) == ("IN", 4000000)
    summary = india_summary([record, {"country": None}])
    assert summary["postings"] == 1 and summary["share_pct"] == 50.0


@pytest.mark.parametrize("location", ["Bengaluru", "Bangalore, India", "Bangalore, IND", "Bengaluru, Karnataka, India"])
def test_city_spellings_merge(location):
    assert place_label(location) == "Bengaluru, India"


def test_mixed_places_stay_and_count_in_each_country():
    mixed = "Bengaluru; San Francisco, CA"
    assert place_label(mixed) == mixed
    assert country_counts([{"location": mixed}, {"location": "Pune"}]) == [
        {"id": "356", "count": 2}, {"id": "840", "count": 1}]

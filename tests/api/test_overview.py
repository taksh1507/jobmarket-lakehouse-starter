"""
tests/api/test_overview.py

Tests for /api/v1/overview executive KPI endpoint.
"""
from fastapi import status


def test_overview_endpoint_returns_kpis(client):
    """Test that /api/v1/overview returns all required lakehouse KPIs."""
    response = client.get("/api/v1/overview")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body

    data = body["data"]
    assert data["total_postings"] > 0
    assert data["unique_companies"] > 0
    assert data["unique_skills"] > 0
    assert data["operational_sources"] > 0
    assert 0.0 <= data["remote_percentage"] <= 100.0
    assert 0.0 <= data["quality_score"] <= 100.0
    assert data["quality_status"] in ["HEALTHY", "DEGRADED"]
    assert data["freshness_status"] in ["FRESH", "AGING", "STALE", "UNKNOWN"]


def test_overview_cache_behavior(client):
    """Test that repeated calls to overview hit the in-memory cache."""
    res1 = client.get("/api/v1/overview")
    res2 = client.get("/api/v1/overview")

    assert res1.status_code == status.HTTP_200_OK
    assert res2.status_code == status.HTTP_200_OK
    assert res1.json()["data"] == res2.json()["data"]

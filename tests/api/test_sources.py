"""
tests/api/test_sources.py

Tests for source distribution and connector reliability endpoints.
"""
from fastapi import status


def test_sources_distribution(client):
    """Test /api/v1/sources/distribution endpoint."""
    response = client.get("/api/v1/sources/distribution")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0
    item = body["data"][0]
    assert "source" in item
    assert "total_postings" in item
    assert "share_of_market_pct" in item


def test_sources_reliability(client):
    """Test /api/v1/sources/reliability endpoint."""
    response = client.get("/api/v1/sources/reliability")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0
    item = body["data"][0]
    assert "source" in item
    assert "total_runs" in item
    assert "successful_runs" in item
    assert "uptime_pct" in item

"""
tests/api/test_geography.py

Tests for locations, work arrangements, and seniority distribution endpoints.
"""
from fastapi import status


def test_locations_endpoint(client):
    """Test /api/v1/locations pagination and data."""
    response = client.get("/api/v1/locations?limit=5")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert len(body["data"]) <= 5
    if body["data"]:
        item = body["data"][0]
        assert "location" in item
        assert "job_count" in item
        assert "pct_of_total" in item


def test_work_arrangements_endpoint(client):
    """Test /api/v1/work-arrangements distribution."""
    response = client.get("/api/v1/work-arrangements")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert isinstance(body["data"], list)
    types = [x["workplace_type"] for x in body["data"]]
    assert len(types) > 0


def test_seniority_endpoint(client):
    """Test /api/v1/seniority experience tiers."""
    response = client.get("/api/v1/seniority")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0
    item = body["data"][0]
    assert "experience_level" in item
    assert "job_count" in item

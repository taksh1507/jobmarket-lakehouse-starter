"""
tests/api/test_hiring.py

Tests for /api/v1/hiring/trends analytics endpoint.
"""
from fastapi import status


def test_hiring_trends_default(client):
    """Test retrieving hiring trends with default pagination."""
    response = client.get("/api/v1/hiring/trends")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0

    item = body["data"][0]
    assert "posting_date" in item
    assert "total_postings" in item
    assert "rolling_avg" in item
    assert item["total_postings"] >= 0


def test_hiring_trends_date_filtering(client):
    """Test filtering hiring trends by date range."""
    response = client.get("/api/v1/hiring/trends?start_date=2026-01-01&end_date=2026-12-31")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert item["posting_date"] >= "2026-01-01"
        assert item["posting_date"] <= "2026-12-31"


def test_hiring_trends_invalid_date_order(client):
    """Test that start_date after end_date returns 400 Bad Request."""
    response = client.get("/api/v1/hiring/trends?start_date=2026-12-31&end_date=2026-01-01")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    body = response.json()
    assert body["error"]["code"] == "INVALID_FILTER"

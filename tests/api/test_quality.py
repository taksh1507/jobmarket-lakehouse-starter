"""
tests/api/test_quality.py

Tests for /api/v1/quality/trends data quality audit endpoint.
"""
from fastapi import status


def test_quality_trends_endpoint(client):
    """Test /api/v1/quality/trends returns quality history."""
    response = client.get("/api/v1/quality/trends")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0

    item = body["data"][0]
    assert "evaluation_date" in item
    assert "source" in item
    assert "quality_score" in item
    assert "pass_threshold" in item
    assert 0.0 <= item["quality_score"] <= 100.0

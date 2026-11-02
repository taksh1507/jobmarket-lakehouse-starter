"""
tests/api/test_salaries.py

Tests for /api/v1/salaries analytics endpoint with strict currency isolation.
"""
from fastapi import status


def test_salaries_default(client):
    """Test retrieving salary benchmarks."""
    response = client.get("/api/v1/salaries")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body
    assert isinstance(body["data"], list)

    if body["data"]:
        item = body["data"][0]
        assert "experience_level" in item
        assert "currency" in item
        assert "sample_size" in item
        assert "avg_salary_min" in item
        assert "avg_salary_max" in item
        assert "median_salary" in item


def test_salaries_currency_filter(client):
    """Test filtering by specific currency code."""
    response = client.get("/api/v1/salaries?currency=EUR")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert item["currency"] == "EUR"


def test_salaries_invalid_currency_code(client):
    """Test that non-alphabetic or invalid length currency code returns 400 or 422."""
    # Invalid character format returns 400
    res_bad = client.get("/api/v1/salaries?currency=123")
    assert res_bad.status_code == status.HTTP_400_BAD_REQUEST
    assert res_bad.json()["error"]["code"] == "INVALID_FILTER"

    # Out of length bounds returns 422
    res_len = client.get("/api/v1/salaries?currency=EUROPE")
    assert res_len.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert res_len.json()["error"]["code"] == "VALIDATION_ERROR"

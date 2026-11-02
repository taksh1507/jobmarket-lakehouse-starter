"""
tests/api/test_errors.py

Tests for error response structures, status codes, and trace headers.
"""
from fastapi import status


def test_404_not_found_envelope(client):
    """Test standard error structure for non-existent routes."""
    response = client.get("/api/v1/non_existent_endpoint")
    assert response.status_code == status.HTTP_404_NOT_FOUND

    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "HTTP_404"
    assert "message" in body["error"]
    assert "request_id" in body["error"]
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time-Ms" in response.headers


def test_422_validation_error_envelope(client):
    """Test standard error structure for parameter validation errors."""
    response = client.get("/api/v1/companies?limit=-10")
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "Invalid parameter" in body["error"]["message"]
    assert "request_id" in body["error"]

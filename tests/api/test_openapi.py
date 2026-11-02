"""
tests/api/test_openapi.py

Tests for OpenAPI schema generation, endpoint coverage, and documentation metadata.
"""
from fastapi import status


def test_openapi_schema_generation(client):
    """Test that /openapi.json contains all 14 required endpoints and metadata."""
    response = client.get("/openapi.json")
    assert response.status_code == status.HTTP_200_OK

    schema = response.json()
    assert "openapi" in schema
    assert "info" in schema
    assert schema["info"]["title"] == "JobMarket Lakehouse Analytics API"
    assert schema["info"]["version"] == "1.0.0"

    paths = schema.get("paths", {})
    expected_endpoints = [
        "/health/live",
        "/health/ready",
        "/api/v1/metadata",
        "/api/v1/overview",
        "/api/v1/hiring/trends",
        "/api/v1/companies",
        "/api/v1/skills",
        "/api/v1/salaries",
        "/api/v1/locations",
        "/api/v1/work-arrangements",
        "/api/v1/seniority",
        "/api/v1/sources/distribution",
        "/api/v1/sources/reliability",
        "/api/v1/quality/trends",
    ]

    for ep in expected_endpoints:
        assert ep in paths, f"Expected endpoint {ep} missing from OpenAPI schema"

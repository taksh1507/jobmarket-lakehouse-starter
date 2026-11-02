"""
tests/api/test_security.py

Tests for CORS headers, localhost binding restrictions, and optional API key authentication.
"""
from fastapi import status
import api.config


def test_cors_headers_allowed_origin(client):
    """Test that allowed local origins receive valid CORS headers."""
    response = client.get("/api/v1/overview", headers={"Origin": "http://localhost:8501"})
    assert response.status_code == status.HTTP_200_OK
    assert response.headers.get("access-control-allow-origin") == "http://localhost:8501"


def test_cors_headers_disallowed_origin(client):
    """Test that untrusted origins do not receive allow origin header."""
    response = client.get("/api/v1/overview", headers={"Origin": "http://evil-tracker.com"})
    assert response.status_code == status.HTTP_200_OK
    assert response.headers.get("access-control-allow-origin") is None


def test_api_key_authentication_enforcement(client, monkeypatch):
    """Test optional constant-time API key verification."""
    monkeypatch.setattr(api.config, "API_KEY", "prod-secret-analytics-key")

    # Missing API key -> 401
    res_missing = client.get("/api/v1/overview")
    assert res_missing.status_code == status.HTTP_401_UNAUTHORIZED
    assert res_missing.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    # Wrong API key -> 401
    res_wrong = client.get("/api/v1/overview", headers={"X-API-Key": "wrong-secret"})
    assert res_wrong.status_code == status.HTTP_401_UNAUTHORIZED
    assert res_wrong.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    # Correct API key -> 200
    res_valid = client.get("/api/v1/overview", headers={"X-API-Key": "prod-secret-analytics-key"})
    assert res_valid.status_code == status.HTTP_200_OK


def test_health_probes_bypass_api_key(client, monkeypatch):
    """Health probes must remain accessible without API key even when key is required."""
    monkeypatch.setattr(api.config, "API_KEY", "prod-secret-analytics-key")

    res_live = client.get("/health/live")
    assert res_live.status_code == status.HTTP_200_OK

    res_ready = client.get("/health/ready")
    assert res_ready.status_code == status.HTTP_200_OK

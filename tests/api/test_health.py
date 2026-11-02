"""
tests/api/test_health.py

Tests for liveness and readiness probe endpoints.
"""
from fastapi import status
from api.services.data_service import data_service


def test_liveness_probe_returns_ok(client):
    """Test that /health/live returns HTTP 200 with ok status."""
    response = client.get("/health/live")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "ok"
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time-Ms" in response.headers


def test_readiness_probe_returns_ready_when_loaded(client):
    """Test that /health/ready returns HTTP 200 and valid dataset status when data is loaded."""
    assert data_service.is_ready is True
    response = client.get("/health/ready")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "ready"
    assert data["ready"] is True
    assert data["datasets_validated"] == 10
    assert data["is_valid"] is True
    assert isinstance(data["generation_id"], str)


def test_readiness_probe_returns_503_when_unready(client, monkeypatch):
    """Test that /health/ready returns HTTP 503 when data is not ready."""
    monkeypatch.setattr(data_service, "_is_ready", False)
    monkeypatch.setattr(data_service, "_active_bundle", None)

    response = client.get("/health/ready")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "DATASET_NOT_READY"

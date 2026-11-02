"""
tests/api/conftest.py

Pytest fixtures for the JobMarket Lakehouse Analytics REST API test suite.
"""
import os
import pytest
from fastapi.testclient import TestClient

import api.config
from api.main import app
from api.services.cache_service import cache_service
from api.services.data_service import data_service


@pytest.fixture(autouse=True)
def reset_api_state(monkeypatch):
    """Ensure clean API state and caches between test invocations."""
    monkeypatch.setattr(api.config, "API_KEY", None)
    if "JOBMARKET_API_KEY" in os.environ:
        monkeypatch.delenv("JOBMARKET_API_KEY", raising=False)
    cache_service.clear()
    if not data_service.is_ready:
        data_service.reload("demo")
    yield
    cache_service.clear()


@pytest.fixture
def client():
    """Reusable FastAPI TestClient."""
    return TestClient(app)

"""
tests/conftest.py

Ensure project root and src/ are in sys.path for test discovery and execution.
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


import pytest


@pytest.fixture
def isolated_greenhouse_transport(monkeypatch, tmp_path):
    """Exercise real parsing/storage without network or project-data writes."""
    import httpx
    from tests.fixtures.mock_responses import MOCK_GREENHOUSE_PAYLOAD
    monkeypatch.chdir(tmp_path)
    async def get(client, url, **kwargs):
        assert str(url).startswith("https://boards-api.greenhouse.io/"), url
        base = MOCK_GREENHOUSE_PAYLOAD["jobs"][0]
        jobs = [{**base, "id": base["id"] + i,
                 "absolute_url": base["absolute_url"] + f"-{i}"} for i in range(4)]
        return httpx.Response(200, json={"jobs": jobs}, request=httpx.Request("GET", url))
    monkeypatch.setattr(httpx.AsyncClient, "get", get)

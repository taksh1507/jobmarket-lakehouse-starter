"""
tests/api/test_skills.py

Tests for /api/v1/skills analytics endpoint.
"""
from fastapi import status


def test_skills_default(client):
    """Test retrieving skills with default settings."""
    response = client.get("/api/v1/skills?limit=10")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) <= 10

    first = body["data"][0]
    assert "skill_name" in first
    assert "skill_category" in first
    assert "demand_count" in first
    assert first["demand_count"] >= 0


def test_skills_search(client):
    """Test searching skills by name."""
    response = client.get("/api/v1/skills?search=python")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert "python" in item["skill_name"].lower()


def test_skills_category_filter(client):
    """Test filtering skills by domain category."""
    response = client.get("/api/v1/skills?category=programming_languages")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert "programming" in item["skill_category"].lower()


def test_skills_sorting(client):
    """Test sorting skills by demand count."""
    response = client.get("/api/v1/skills?sort=-demand_count&limit=5")
    assert response.status_code == status.HTTP_200_OK
    counts = [x["demand_count"] for x in response.json()["data"]]
    assert counts == sorted(counts, reverse=True)

"""
tests/api/test_pagination.py

Tests for pagination controls, page slicing, boundaries, and metadata.
"""
from fastapi import status


def test_pagination_defaults(client):
    """Test that default limit is 20 and offset is 0."""
    response = client.get("/api/v1/skills")
    assert response.status_code == status.HTTP_200_OK
    meta = response.json()["meta"]
    assert meta["limit"] == 20
    assert meta["offset"] == 0
    assert "total" in meta
    assert "has_next" in meta


def test_pagination_limit_and_offset(client):
    """Test custom limit and offset slicing."""
    res1 = client.get("/api/v1/skills?limit=5&offset=0")
    res2 = client.get("/api/v1/skills?limit=5&offset=5")

    assert res1.status_code == status.HTTP_200_OK
    assert res2.status_code == status.HTTP_200_OK

    page1_items = res1.json()["data"]
    page2_items = res2.json()["data"]

    assert len(page1_items) == 5
    assert len(page2_items) == 5

    # Check that pages are distinct
    names1 = [x["skill_name"] for x in page1_items]
    names2 = [x["skill_name"] for x in page2_items]
    assert set(names1).isdisjoint(set(names2))


def test_pagination_out_of_bounds_validation(client):
    """Test that invalid limits or offsets return 422 Unprocessable Entity."""
    # Limit too small (<1)
    res_zero = client.get("/api/v1/skills?limit=0")
    assert res_zero.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Limit too large (>100)
    res_large = client.get("/api/v1/skills?limit=101")
    assert res_large.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Negative offset (<0)
    res_neg = client.get("/api/v1/skills?offset=-1")
    assert res_neg.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

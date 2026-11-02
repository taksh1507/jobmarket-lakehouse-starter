"""
tests/api/test_companies.py

Tests for /api/v1/companies analytics endpoint.
"""
from fastapi import status


def test_companies_default_pagination(client):
    """Test retrieving top hiring companies with default pagination."""
    response = client.get("/api/v1/companies?limit=10")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body
    assert len(body["data"]) <= 10
    assert body["meta"]["limit"] == 10
    assert body["meta"]["offset"] == 0

    first = body["data"][0]
    assert "company_name" in first
    assert "total_postings" in first
    assert first["total_postings"] >= 0


def test_companies_search_filter(client):
    """Test case-insensitive search filtering on company name."""
    response = client.get("/api/v1/companies?search=ashby")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert "ashby" in item["company_name"].lower()


def test_companies_min_postings_filter(client):
    """Test min_postings threshold filter."""
    response = client.get("/api/v1/companies?min_postings=5")
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    for item in body["data"]:
        assert item["total_postings"] >= 5


def test_companies_sorting(client):
    """Test ascending and descending sorting."""
    # Descending sort by postings
    res_desc = client.get("/api/v1/companies?sort=-total_postings&limit=5")
    assert res_desc.status_code == status.HTTP_200_OK
    postings_desc = [x["total_postings"] for x in res_desc.json()["data"]]
    assert postings_desc == sorted(postings_desc, reverse=True)

    # Ascending sort by company name
    res_asc = client.get("/api/v1/companies?sort=company_name&limit=5")
    assert res_asc.status_code == status.HTTP_200_OK
    names = [x["company_name"] for x in res_asc.json()["data"]]
    assert names == sorted(names)


def test_companies_invalid_sort_field(client):
    """Test that unauthorized sort field returns 400 Bad Request."""
    response = client.get("/api/v1/companies?sort=unauthorized_column")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"]["code"] == "INVALID_FILTER"

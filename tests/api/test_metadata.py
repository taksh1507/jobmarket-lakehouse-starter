"""
tests/api/test_metadata.py

Tests for /api/v1/metadata generation inspection endpoint.
"""
from fastapi import status


def test_metadata_endpoint_structure(client):
    """Test that /api/v1/metadata returns active generation metadata and dataset health matrix."""
    response = client.get("/api/v1/metadata")
    assert response.status_code == status.HTTP_200_OK

    body = response.json()
    assert "data" in body
    assert "meta" in body

    data = body["data"]
    assert "generation_id" in data
    assert "status" in data
    assert "data_mode" in data
    assert "freshness_status" in data
    assert "freshness_age_hours" in data
    assert "datasets" in data
    assert isinstance(data["datasets"], list)
    assert len(data["datasets"]) == 10

    # Verify each dataset has required metadata
    for ds in data["datasets"]:
        assert "name" in ds
        assert "row_count" in ds
        assert "col_count" in ds
        assert "status" in ds
        assert ds["row_count"] >= 0
        assert ds["col_count"] > 0

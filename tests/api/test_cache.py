"""
tests/api/test_cache.py

Tests for in-memory cache lifecycle, hits, misses, TTL, and generation invalidation.
"""
from fastapi import status
from api.services.cache_service import cache_service


def test_cache_hits_and_stats(client):
    """Test cache hits, misses, and telemetry counters."""
    cache_service.clear()
    stats_init = cache_service.stats()
    assert stats_init["hits"] == 0
    assert stats_init["misses"] == 0

    # First request: cache miss
    res1 = client.get("/api/v1/overview")
    assert res1.status_code == status.HTTP_200_OK
    stats_after1 = cache_service.stats()
    assert stats_after1["hits"] == 0
    assert stats_after1["misses"] == 1

    # Second request: cache hit
    res2 = client.get("/api/v1/overview")
    assert res2.status_code == status.HTTP_200_OK
    stats_after2 = cache_service.stats()
    assert stats_after2["hits"] == 1
    assert stats_after2["misses"] == 1
    assert stats_after2["hit_ratio"] == 0.5


def test_cache_generation_invalidation(client):
    """Test that cache entries are invalidated when active generation changes."""
    cache_service.clear()
    client.get("/api/v1/overview")
    assert cache_service.stats()["size"] == 1

    # Invalidate by querying with a different generation id directly
    cache_service.get(generation_id="simulated_new_generation_999", endpoint="overview", params={"endpoint": "overview"})
    # Old cache must be cleared and new generation assigned
    assert cache_service.stats()["active_generation"] == "simulated_new_generation_999"
    assert cache_service.stats()["size"] == 0

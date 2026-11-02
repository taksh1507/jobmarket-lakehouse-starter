"""
api/services/cache_service.py

In-process memory cache for transformed analytical queries.
Features automatic generation-based invalidation, TTL expiration, and bounded capacity.
"""
import hashlib
import json
import logging
import time
from threading import Lock
from typing import Any, Dict, Optional, Tuple

from api.config import CACHE_TTL_SECONDS

logger = logging.getLogger("api.services.cache")


class CacheService:
    def __init__(self, default_ttl: int = CACHE_TTL_SECONDS, max_entries: int = 1000):
        self._default_ttl = default_ttl
        self._max_entries = max_entries
        self._cache: Dict[str, Tuple[Any, float, str]] = {}  # key -> (value, expiry_timestamp, generation_id)
        self._active_generation_id: Optional[str] = None
        self._lock = Lock()
        self._hits = 0
        self._misses = 0

    def _make_key(self, endpoint: str, params: Dict[str, Any]) -> str:
        serialized = json.dumps(params, sort_keys=True, default=str)
        hash_digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
        return f"{endpoint}:{hash_digest}"

    def get(self, generation_id: str, endpoint: str, params: Dict[str, Any]) -> Optional[Any]:
        """Retrieve cached value if valid, unexpired, and matches current generation."""
        key = self._make_key(endpoint, params)
        now = time.time()

        with self._lock:
            # Automatic generation invalidation
            if self._active_generation_id != generation_id:
                logger.info(f"Generation changed ({self._active_generation_id} -> {generation_id}). Purging cache.")
                self._cache.clear()
                self._active_generation_id = generation_id
                self._misses += 1
                return None

            entry = self._cache.get(key)
            if entry is None:
                self._misses += 1
                return None

            val, expiry, entry_gen = entry
            if entry_gen != generation_id or now > expiry:
                # Expired
                del self._cache[key]
                self._misses += 1
                return None

            self._hits += 1
            return val

    def set(
        self,
        generation_id: str,
        endpoint: str,
        params: Dict[str, Any],
        value: Any,
        ttl: Optional[int] = None
    ) -> None:
        """Store transformed analytical result with TTL."""
        key = self._make_key(endpoint, params)
        ttl_seconds = ttl if ttl is not None else self._default_ttl
        expiry = time.time() + ttl_seconds

        with self._lock:
            if self._active_generation_id != generation_id:
                self._cache.clear()
                self._active_generation_id = generation_id

            # Bounded capacity eviction
            if len(self._cache) >= self._max_entries:
                # Remove oldest expired or first key
                first_key = next(iter(self._cache))
                del self._cache[first_key]

            self._cache[key] = (value, expiry, generation_id)

    def clear(self) -> None:
        """Explicitly clear the in-memory cache."""
        with self._lock:
            self._cache.clear()
            self._active_generation_id = None

    def stats(self) -> Dict[str, Any]:
        """Return cache telemetry."""
        with self._lock:
            total = self._hits + self._misses
            hit_ratio = round(self._hits / total, 3) if total > 0 else 0.0
            return {
                "size": len(self._cache),
                "hits": self._hits,
                "misses": self._misses,
                "hit_ratio": hit_ratio,
                "active_generation": self._active_generation_id,
            }


# Global cache instance
cache_service = CacheService()

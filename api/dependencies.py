"""
api/dependencies.py

FastAPI dependency injection providers for DataBundle, caching, pagination,
and optional constant-time API key security.
"""
import secrets
from typing import Optional
from fastapi import Header, Query

import api.config
from api.exceptions import AuthenticationException
from api.services.cache_service import CacheService, cache_service
from api.services.data_service import DataService, data_service
from dashboard.data.loader import DataBundle


def get_data_bundle() -> DataBundle:
    """Dependency returning the active validated DataBundle or raising HTTP 503."""
    return data_service.get_bundle()


def get_cache() -> CacheService:
    """Dependency returning the in-memory CacheService singleton."""
    return cache_service


def verify_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key", description="Optional API access key")
) -> None:
    """
    Verify API key if configured via JOBMARKET_API_KEY environment variable.
    If no key is configured on the server, local requests are permitted.
    If configured, uses constant-time string comparison to prevent timing attacks.
    """
    configured_key = api.config.API_KEY
    if configured_key is not None and configured_key.strip():
        if not x_api_key:
            raise AuthenticationException("API key required via X-API-Key header.")
        if not secrets.compare_digest(x_api_key.strip(), configured_key.strip()):
            raise AuthenticationException("Invalid API key provided.")


class PaginationParams:
    def __init__(
        self,
        limit: int = Query(20, ge=1, le=100, description="Page record limit (1-100)"),
        offset: int = Query(0, ge=0, description="Record offset index (>= 0)"),
        sort: Optional[str] = Query(None, description="Optional sort field (prefix '-' for descending)"),
    ):
        self.limit = limit
        self.offset = offset
        self.sort = sort

"""
api/routes/hiring.py

Hiring trends analytics endpoint.
"""
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import HiringTrendItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1/hiring", tags=["Analytics: Hiring Trends"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/trends",
    response_model=PaginatedResponse[HiringTrendItem],
    summary="Daily Hiring Trends & Velocity",
    description="Retrieve daily job posting volume, remote share, and 7-day rolling average with date filtering.",
)
def get_hiring_trends(
    start_date: Optional[date] = Query(None, description="Filter postings on or after this date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="Filter postings on or before this date (YYYY-MM-DD)"),
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[HiringTrendItem]:
    cache_params = {
        "start_date": str(start_date) if start_date else None,
        "end_date": str(end_date) if end_date else None,
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "hiring_trends", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_hiring_trends(
        bundle=bundle,
        start_date=start_date,
        end_date=end_date,
        limit=pagination.limit,
        offset=pagination.offset,
        sort=pagination.sort,
    )

    response = PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            generation_id=bundle.generation_id,
            data_mode=bundle.cache_mode,
            generated_at=bundle.generation_timestamp,
            total=total,
            limit=pagination.limit,
            offset=pagination.offset,
            has_next=(pagination.offset + pagination.limit) < total,
        ),
    )
    cache.set(bundle.generation_id, "hiring_trends", cache_params, response)
    return response

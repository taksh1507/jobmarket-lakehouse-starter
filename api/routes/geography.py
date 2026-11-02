"""
api/routes/geography.py

Geographic distribution, remote workplace models, and seniority distribution endpoints.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import LocationItem, SeniorityItem, WorkArrangementItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1", tags=["Analytics: Geography & Workforce"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/locations",
    response_model=PaginatedResponse[LocationItem],
    summary="Geographic Hub Distribution",
    description="Analyze regional talent demand across cities, states, and countries.",
)
def get_locations(
    search: Optional[str] = Query(None, max_length=100, description="Location search query"),
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[LocationItem]:
    cache_params = {
        "search": search.lower() if search else None,
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "locations", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_locations(
        bundle=bundle,
        search=search,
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
    cache.set(bundle.generation_id, "locations", cache_params, response)
    return response


@router.get(
    "/work-arrangements",
    response_model=PaginatedResponse[WorkArrangementItem],
    summary="Remote vs. Onsite Distribution",
    description="Breakdown of postings across Remote, Hybrid, Onsite, and Unspecified arrangements.",
)
def get_work_arrangements(
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[WorkArrangementItem]:
    cache_params = {
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "work_arrangements", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_work_arrangements(
        bundle=bundle,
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
    cache.set(bundle.generation_id, "work_arrangements", cache_params, response)
    return response


@router.get(
    "/seniority",
    response_model=PaginatedResponse[SeniorityItem],
    summary="Seniority Level Distribution",
    description="Distribution of active job postings across experience-level tiers.",
)
def get_seniority(
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[SeniorityItem]:
    cache_params = {
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "seniority", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_seniority(
        bundle=bundle,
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
    cache.set(bundle.generation_id, "seniority", cache_params, response)
    return response

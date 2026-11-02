"""
api/routes/companies.py

Company hiring analytics endpoint.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import CompanyVolumeItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1", tags=["Analytics: Companies"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/companies",
    response_model=PaginatedResponse[CompanyVolumeItem],
    summary="Company Hiring Volumes",
    description="Analyze top hiring enterprises, role counts, and remote workplace adoption per employer.",
)
def get_companies(
    search: Optional[str] = Query(None, max_length=100, description="Case-insensitive company name search keyword"),
    min_postings: Optional[int] = Query(None, ge=1, description="Filter organizations with at least N postings"),
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[CompanyVolumeItem]:
    cache_params = {
        "search": search.lower() if search else None,
        "min_postings": min_postings,
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "companies", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_companies(
        bundle=bundle,
        search=search,
        min_postings=min_postings,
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
    cache.set(bundle.generation_id, "companies", cache_params, response)
    return response

"""
api/routes/quality.py

Data quality trends and evaluation audit endpoint.
"""
from fastapi import APIRouter, Depends

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import QualityTrendItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1/quality", tags=["Analytics: Data Quality"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/trends",
    response_model=PaginatedResponse[QualityTrendItem],
    summary="Data Quality Audit Trends",
    description="Track historical data quality scores, records evaluated, and pass/fail gate compliance.",
)
def get_quality_trends(
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[QualityTrendItem]:
    cache_params = {
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "quality_trends", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_quality_trends(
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
    cache.set(bundle.generation_id, "quality_trends", cache_params, response)
    return response

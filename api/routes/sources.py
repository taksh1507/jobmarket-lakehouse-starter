"""
api/routes/sources.py

Ingestion source distribution and connector reliability telemetry endpoints.
"""
from fastapi import APIRouter, Depends

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import SourceDistributionItem, SourceReliabilityItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1/sources", tags=["Analytics: Sources & Connectors"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/distribution",
    response_model=PaginatedResponse[SourceDistributionItem],
    summary="Source Posting Distribution",
    description="Breakdown of postings across upstream recruitment API providers.",
)
def get_source_distribution(
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[SourceDistributionItem]:
    cache_params = {
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "source_distribution", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_source_distribution(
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
    cache.set(bundle.generation_id, "source_distribution", cache_params, response)
    return response


@router.get(
    "/reliability",
    response_model=PaginatedResponse[SourceReliabilityItem],
    summary="Connector Reliability & Error Telemetry",
    description="Uptime, success rates, failed executions, and error rates per ingestion connector.",
)
def get_source_reliability(
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[SourceReliabilityItem]:
    cache_params = {
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "source_reliability", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_source_reliability(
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
    cache.set(bundle.generation_id, "source_reliability", cache_params, response)
    return response

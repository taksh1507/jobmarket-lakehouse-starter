"""
api/routes/overview.py

Executive overview KPI endpoint.
"""
from fastapi import APIRouter, Depends

from api.dependencies import get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import OverviewData
from api.schemas.common import ItemMeta, ItemResponse
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1", tags=["Analytics: Executive Overview"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/overview",
    response_model=ItemResponse[OverviewData],
    summary="Executive Overview KPIs",
    description="High-level labor market KPIs, hiring velocity, remote adoption, and pipeline quality.",
)
def get_overview(
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> ItemResponse[OverviewData]:
    cache_key_params = {"endpoint": "overview"}
    cached = cache.get(bundle.generation_id, "overview", cache_key_params)
    if cached is not None:
        return cached

    overview_data = AnalyticsService.get_overview(bundle)
    response = ItemResponse(
        data=overview_data,
        meta=ItemMeta(
            generation_id=bundle.generation_id,
            data_mode=bundle.cache_mode,
            generated_at=bundle.generation_timestamp,
        ),
    )
    cache.set(bundle.generation_id, "overview", cache_key_params, response)
    return response

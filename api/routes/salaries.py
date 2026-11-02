"""
api/routes/salaries.py

Salary intelligence analytics endpoint with strict currency boundary enforcement.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.exceptions import InvalidFilterException
from api.schemas.analytics import SalaryBenchmarkItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1", tags=["Analytics: Salaries"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/salaries",
    response_model=PaginatedResponse[SalaryBenchmarkItem],
    summary="Salary Benchmarks by Seniority",
    description="Analyze role compensation ranges (min, median, max) with strict currency boundary isolation.",
)
def get_salaries(
    currency: Optional[str] = Query(None, min_length=3, max_length=3, description="ISO 4217 Currency Code (e.g. 'EUR', 'USD')"),
    seniority: Optional[str] = Query(None, max_length=50, description="Seniority tier (e.g. 'Senior', 'Entry')"),
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[SalaryBenchmarkItem]:
    norm_currency = currency.upper() if currency else None

    # Validate currency code format
    if norm_currency and not norm_currency.isalpha():
        raise InvalidFilterException(f"Invalid currency code format '{currency}'. Expected 3-letter ISO code.")

    cache_params = {
        "currency": norm_currency,
        "seniority": seniority.lower() if seniority else None,
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "salaries", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_salaries(
        bundle=bundle,
        currency=norm_currency,
        seniority=seniority,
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
    cache.set(bundle.generation_id, "salaries", cache_params, response)
    return response

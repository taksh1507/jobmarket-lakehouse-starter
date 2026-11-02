"""
api/routes/skills.py

Skill demand analytics endpoint.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from api.dependencies import PaginationParams, get_cache, get_data_bundle, verify_api_key
from api.schemas.analytics import SkillDemandItem
from api.schemas.common import PaginatedResponse, PaginationMeta
from api.services.analytics_service import AnalyticsService
from api.services.cache_service import CacheService
from dashboard.data.loader import DataBundle

router = APIRouter(prefix="/api/v1", tags=["Analytics: Skills"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/skills",
    response_model=PaginatedResponse[SkillDemandItem],
    summary="Skill Demand Taxonomy",
    description="Explore high-demand technology competencies, domain categories, and market penetration.",
)
def get_skills(
    search: Optional[str] = Query(None, max_length=100, description="Case-insensitive skill name search"),
    category: Optional[str] = Query(None, max_length=100, description="Domain category filter (e.g. programming_languages)"),
    pagination: PaginationParams = Depends(),
    bundle: DataBundle = Depends(get_data_bundle),
    cache: CacheService = Depends(get_cache),
) -> PaginatedResponse[SkillDemandItem]:
    cache_params = {
        "search": search.lower() if search else None,
        "category": category.lower() if category else None,
        "limit": pagination.limit,
        "offset": pagination.offset,
        "sort": pagination.sort,
    }
    cached = cache.get(bundle.generation_id, "skills", cache_params)
    if cached is not None:
        return cached

    items, total = AnalyticsService.get_skills(
        bundle=bundle,
        search=search,
        category=category,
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
    cache.set(bundle.generation_id, "skills", cache_params, response)
    return response

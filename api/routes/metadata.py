"""
api/routes/metadata.py

Lakehouse generation metadata endpoint.
"""
from fastapi import APIRouter, Depends

from api.dependencies import get_data_bundle, verify_api_key
from api.schemas.common import ItemMeta, ItemResponse
from api.schemas.health import DatasetMeta, MetadataResponse
from dashboard.data.loader import DataBundle
from dashboard.data.metrics import compute_freshness_status

router = APIRouter(prefix="/api/v1", tags=["Lakehouse Metadata"], dependencies=[Depends(verify_api_key)])


@router.get(
    "/metadata",
    response_model=ItemResponse[MetadataResponse],
    summary="Active Generation Metadata",
    description="Inspect active Lakehouse Gold generation, validation health matrix, and freshness age.",
)
def get_metadata(bundle: DataBundle = Depends(get_data_bundle)) -> ItemResponse[MetadataResponse]:
    val = bundle.validation_report
    freshness_code, age_hours, _ = compute_freshness_status(bundle.generation_timestamp)

    datasets_meta = []
    for name, stats in val.dataset_summaries.items():
        datasets_meta.append(
            DatasetMeta(
                name=name,
                row_count=stats.get("row_count", 0),
                col_count=stats.get("col_count", 0),
                status=stats.get("status", "UNKNOWN"),
            )
        )

    meta_payload = MetadataResponse(
        generation_id=bundle.generation_id,
        status=bundle.manifest.get("status", "COMMITTED"),
        data_mode=bundle.cache_mode,
        created_at=bundle.generation_timestamp,
        last_synced_at=bundle.last_synced_at,
        freshness_status=freshness_code,
        freshness_age_hours=age_hours,
        datasets=datasets_meta,
    )

    return ItemResponse(
        data=meta_payload,
        meta=ItemMeta(
            generation_id=bundle.generation_id,
            data_mode=bundle.cache_mode,
            generated_at=bundle.generation_timestamp,
        ),
    )

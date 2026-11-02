"""
api/routes/health.py

Health check and readiness probe endpoints.
"""
from fastapi import APIRouter, Depends, status

from api.exceptions import DatasetNotReadyException
from api.schemas.health import LivenessResponse, ReadinessResponse
from api.services.data_service import DataService, data_service

router = APIRouter(tags=["Health & Probes"])


@router.get(
    "/health/live",
    response_model=LivenessResponse,
    status_code=status.HTTP_200_OK,
    summary="Process Liveness Probe",
    description="Returns lightweight process health without triggering expensive data operations.",
)
def get_liveness() -> LivenessResponse:
    return LivenessResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Lakehouse Dataset Readiness Probe",
    description="Verifies that a valid Lakehouse Gold generation is loaded, validated, and ready for queries.",
    responses={
        503: {"description": "Lakehouse datasets are missing, corrupt, or failed validation."}
    },
)
def get_readiness() -> ReadinessResponse:
    if not data_service.is_ready or data_service.active_bundle is None:
        raise DatasetNotReadyException("Lakehouse Gold datasets are not loaded or failed validation.")

    bundle = data_service.active_bundle
    val = bundle.validation_report
    return ReadinessResponse(
        status="ready",
        ready=True,
        data_mode=bundle.cache_mode,
        generation_id=bundle.generation_id,
        datasets_validated=val.datasets_validated,
        is_valid=val.is_valid,
    )

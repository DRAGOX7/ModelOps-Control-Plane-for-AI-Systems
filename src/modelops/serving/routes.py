from fastapi import APIRouter

from modelops.core.config import get_settings
from modelops.serving.schemas import HealthResponse, MetadataResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/metadata", response_model=MetadataResponse)
def metadata() -> MetadataResponse:
    settings = get_settings()

    return MetadataResponse(
        app_name=settings.app_name,
        environment=settings.app_env,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
    )

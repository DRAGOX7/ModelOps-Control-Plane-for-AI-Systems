import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from modelops.audit.logger import write_audit_event
from modelops.core.config import get_settings
from modelops.core.logging import configure_logging
from modelops.serving.errors import ApiErrorCode, build_error_detail, validation_exception_handler
from modelops.serving.identity_routes import router as identity_router
from modelops.serving.job_composition import get_job_service, shutdown_job_service
from modelops.serving.job_routes import router as job_router
from modelops.serving.promotion_composition import reset_promotion_service
from modelops.serving.promotion_routes import router as promotion_router
from modelops.serving.routes import router
from modelops.serving.security_composition import reset_authorization_service
from modelops.serving.state_composition import reset_state_components
from modelops.serving.timeout import install_request_timeout_middleware
from modelops.serving.v1_routes import router as v1_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info("application startup started")
    get_job_service()
    logger.info("application startup complete")
    try:
        yield
    finally:
        logger.info("application shutdown started")
        shutdown_job_service()
        reset_promotion_service()
        reset_authorization_service()
        reset_state_components()
        logger.info("application shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        description="ModelOps Control Plane inference and lifecycle API.",
        lifespan=lifespan,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )

    @app.middleware("http")
    async def enforce_v1_json_body_size(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        settings = get_settings()
        content_type = request.headers.get("content-type", "")
        content_length = request.headers.get("content-length")

        if (
            request.url.path.startswith("/v1/")
            and "application/json" in content_type
            and content_length is not None
            and int(content_length) > settings.modelops_max_json_body_bytes
        ):
            write_audit_event(
                event_type="PAYLOAD_REJECTED",
                actor_key=request.headers.get("x-api-key"),
                route=request.url.path,
                method=request.method,
                status="failed",
                reason="JSON request body exceeds the configured size limit.",
                metadata={"limit_bytes": settings.modelops_max_json_body_bytes},
            )
            return JSONResponse(
                status_code=413,
                content={
                    "detail": build_error_detail(
                        error_code=ApiErrorCode.PAYLOAD_TOO_LARGE,
                        message="JSON request body exceeds the configured size limit.",
                        details={"limit_bytes": settings.modelops_max_json_body_bytes},
                    )
                },
            )

        return await call_next(request)

    install_request_timeout_middleware(
        app,
        timeout_seconds=settings.modelops_request_timeout_seconds,
    )

    app.include_router(router)
    app.include_router(v1_router)
    app.include_router(job_router)
    app.include_router(promotion_router)
    app.include_router(identity_router)
    app.mount("/metrics", make_asgi_app())

    def custom_openapi() -> dict[str, object]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        if isinstance(components, dict):
            schemes = components.setdefault("securitySchemes", {})
            if isinstance(schemes, dict):
                schemes["ApiKeyAuth"] = {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-API-Key",
                    "description": "Identity-backed or legacy migration API credential.",
                }
        paths = schema.get("paths", {})
        if isinstance(paths, dict):
            for path, operations in paths.items():
                if not isinstance(operations, dict) or not path.startswith("/v1/"):
                    continue
                if path in {"/v1/health", "/v1/health/live", "/v1/health/ready", "/v1/metadata"}:
                    continue
                for operation in operations.values():
                    if isinstance(operation, dict):
                        operation["security"] = [{"ApiKeyAuth": []}]
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]

    return app


app = create_app()

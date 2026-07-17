import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from prometheus_client import make_asgi_app

from modelops.audit.logger import write_audit_event
from modelops.core.config import get_settings
from modelops.core.correlation import new_context, reset_context, set_context
from modelops.core.logging import configure_logging
from modelops.release import VERSION
from modelops.serving.deployment_composition import reset_deployment_service
from modelops.serving.deployment_routes import router as deployment_router
from modelops.serving.errors import ApiErrorCode, build_error_detail, validation_exception_handler
from modelops.serving.identity_routes import router as identity_router
from modelops.serving.job_composition import get_job_service, shutdown_job_service
from modelops.serving.job_routes import router as job_router
from modelops.serving.logging import log_event
from modelops.serving.promotion_composition import reset_promotion_service
from modelops.serving.promotion_routes import router as promotion_router
from modelops.serving.reliability_composition import reset_reliability_service
from modelops.serving.reliability_routes import router as reliability_router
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
        reset_reliability_service()
        reset_state_components()
        reset_deployment_service()
        logger.info("application shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.modelops_log_format)

    app = FastAPI(
        title=settings.app_name,
        version=VERSION,
        description="ModelOps Control Plane inference and lifecycle API.",
        lifespan=lifespan,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_exception_handler,
    )

    @app.middleware("http")
    async def observe_request(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        context = new_context(
            request_id=request.headers.get("x-request-id"),
            correlation_id=request.headers.get("x-correlation-id"),
            traceparent=(
                request.headers.get("traceparent")
                if settings.modelops_trace_context_enabled
                else None
            ),
        )
        token = set_context(context)
        request.state.request_id = context.request_id
        request.state.correlation_id = context.correlation_id
        started = perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            duration_seconds = perf_counter() - started
            status_code = response.status_code if response is not None else 500
            route_group = _route_group(request.url.path)
            from modelops.reliability.sli import is_eligible_request
            from modelops.serving.metrics import record_http_request

            if is_eligible_request(request.url.path, status_code):
                record_http_request(
                    route_group=route_group,
                    method=request.method,
                    status_code=status_code,
                    duration_seconds=duration_seconds,
                )
            log_event(
                "http_request_completed",
                route_group=route_group,
                method=request.method,
                status=status_code,
                duration_ms=round(duration_seconds * 1000, 3),
            )
            if response is not None:
                response.headers["X-Request-ID"] = context.request_id
                response.headers["X-Correlation-ID"] = context.correlation_id
                response.headers["X-Trace-ID"] = context.trace.trace_id
            reset_context(token)

    @app.middleware("http")
    async def enforce_deployment_maintenance(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        from modelops.deployment.maintenance import is_maintenance_enabled

        if (
            is_maintenance_enabled(settings.modelops_maintenance_mode_file)
            and request.url.path.startswith("/v1/")
            and request.method != "GET"
            and not request.url.path.startswith("/v1/health")
        ):
            return JSONResponse(
                status_code=503,
                content={
                    "detail": build_error_detail(
                        error_code=ApiErrorCode.DEPLOYMENT_MAINTENANCE,
                        message="Deployment maintenance is active; mutable operations are paused.",
                        details={"retryable": True},
                    )
                },
            )
        return await call_next(request)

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
    app.include_router(reliability_router)
    app.include_router(deployment_router)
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


def _route_group(path: str) -> str:
    if path.startswith("/v1/health") or path == "/health":
        return "health"
    if path.startswith("/v1/reliability"):
        return "reliability"
    if path.startswith("/v1/predictions") or path.startswith("/predict"):
        return "predictions"
    if path.startswith("/v1/jobs"):
        return "jobs"
    if path.startswith("/v1/models") or path.startswith("/model"):
        return "models"
    if path.startswith("/v1/monitoring") or path.startswith("/monitoring"):
        return "monitoring"
    if path.startswith("/v1/admin"):
        return "admin"
    if path.startswith("/metrics"):
        return "metrics"
    if path.startswith("/docs") or path in {"/openapi.json", "/redoc"}:
        return "documentation"
    return "other"


app = create_app()

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

from modelops.serving.errors import request_timeout_detail
from modelops.serving.metrics import record_request_timeout

logger = logging.getLogger(__name__)

TIMEOUT_EXCLUDED_PATHS = {
    "/health",
    "/v1/health",
    "/v1/health/live",
    "/v1/health/ready",
    "/metrics",
    "/metrics/",
    "/docs",
    "/openapi.json",
    "/redoc",
}


def is_timeout_excluded_path(path: str) -> bool:
    if path in TIMEOUT_EXCLUDED_PATHS:
        return True
    return path.startswith("/docs/") or path.startswith("/metrics/")


def _timeout_route_group(path: str) -> str:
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
    if path.startswith("/metrics"):
        return "metrics"
    if path.startswith("/docs") or path in {"/openapi.json", "/redoc"}:
        return "documentation"
    return "other"


def install_request_timeout_middleware(app: FastAPI, *, timeout_seconds: float) -> None:
    @app.middleware("http")
    async def enforce_request_timeout(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if is_timeout_excluded_path(request.url.path):
            return await call_next(request)

        try:
            return await asyncio.wait_for(call_next(request), timeout=timeout_seconds)
        except (TimeoutError, asyncio.TimeoutError):
            record_request_timeout(_timeout_route_group(request.url.path))
            request_id = request.headers.get("x-request-id")
            logger.warning(
                "Request timed out: method=%s route=%s timeout_seconds=%s request_id=%s",
                request.method,
                request.url.path,
                timeout_seconds,
                request_id,
            )
            return JSONResponse(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                content={"detail": request_timeout_detail(timeout_seconds)},
            )

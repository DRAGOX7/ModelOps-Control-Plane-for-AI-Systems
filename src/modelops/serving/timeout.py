from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

from modelops.serving.errors import request_timeout_detail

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

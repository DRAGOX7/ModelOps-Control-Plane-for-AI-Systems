"""Bounded request-body handling for protected product API JSON payloads."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from modelops.audit.logger import write_audit_event
from modelops.serving.errors import ApiErrorCode, build_error_detail

MaxBytesProvider = Callable[[], int]


class _RequestBodyTooLargeError(Exception):
    """Raised internally before an oversized JSON body reaches request parsing."""


class JSONBodySizeLimitMiddleware:
    """Enforce the JSON size limit for /v1 requests with or without Content-Length."""

    def __init__(self, app: ASGIApp, *, max_bytes_provider: MaxBytesProvider) -> None:
        self.app = app
        self.max_bytes_provider = max_bytes_provider

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not _is_limited_json_request(scope):
            await self.app(scope, receive, send)
            return

        max_bytes = self.max_bytes_provider()
        content_length = _content_length(scope)
        if content_length is not None and content_length > max_bytes:
            await _reject_payload(scope, send, max_bytes)
            return

        received_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > max_bytes:
                    raise _RequestBodyTooLargeError
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _RequestBodyTooLargeError:
            if response_started:
                raise
            await _reject_payload(scope, send, max_bytes)


def install_json_body_size_limit_middleware(
    app: FastAPI,
    *,
    max_bytes_provider: MaxBytesProvider,
) -> None:
    """Install a streaming JSON size guard before FastAPI parses request bodies."""
    app.add_middleware(JSONBodySizeLimitMiddleware, max_bytes_provider=max_bytes_provider)


def _is_limited_json_request(scope: Scope) -> bool:
    if scope["type"] != "http" or not scope.get("path", "").startswith("/v1/"):
        return False
    content_type = _header_value(scope, b"content-type")
    return content_type is not None and "application/json" in content_type.lower()


def _content_length(scope: Scope) -> int | None:
    raw_value = _header_value(scope, b"content-length")
    if raw_value is None:
        return None
    try:
        value = int(raw_value)
    except ValueError:
        return None
    return value if value >= 0 else None


def _header_value(scope: Scope, name: bytes) -> str | None:
    for header_name, value in scope.get("headers", []):
        if header_name.lower() == name:
            return bytes(value).decode("latin-1")
    return None


async def _reject_payload(scope: Scope, send: Send, max_bytes: int) -> None:
    write_audit_event(
        event_type="PAYLOAD_REJECTED",
        actor_key=_header_value(scope, b"x-api-key"),
        route=scope.get("path"),
        method=scope.get("method"),
        status="failed",
        reason="JSON request body exceeds the configured size limit.",
        metadata={"limit_bytes": max_bytes},
    )
    response = JSONResponse(
        status_code=413,
        content={
            "detail": build_error_detail(
                error_code=ApiErrorCode.PAYLOAD_TOO_LARGE,
                message="JSON request body exceeds the configured size limit.",
                details={"limit_bytes": max_bytes},
            )
        },
    )
    await response(scope, _empty_receive, send)


async def _empty_receive() -> Message:
    return {"type": "http.disconnect"}

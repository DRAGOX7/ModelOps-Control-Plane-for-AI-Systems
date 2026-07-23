from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any, cast

import pytest
from starlette.types import Message, Receive, Scope, Send

from modelops.serving.errors import ApiErrorCode
from modelops.serving.request_size import JSONBodySizeLimitMiddleware

ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def _scope(*, path: str = "/v1/predictions", content_length: int | None = None) -> Scope:
    headers: list[tuple[bytes, bytes]] = [(b"content-type", b"application/json")]
    if content_length is not None:
        headers.append((b"content-length", str(content_length).encode("ascii")))
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }


def _invoke(app: ASGIApp, scope: Scope, chunks: list[bytes]) -> list[Message]:
    async def run() -> list[Message]:
        pending = iter(
            {
                "type": "http.request",
                "body": chunk,
                "more_body": index < len(chunks) - 1,
            }
            for index, chunk in enumerate(chunks)
        )
        sent: list[Message] = []

        async def receive() -> Message:
            try:
                return next(pending)
            except StopIteration:
                return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            sent.append(message)

        await app(scope, receive, send)
        return sent

    return asyncio.run(run())


def _response_body(messages: list[Message]) -> dict[str, Any]:
    body = b"".join(message.get("body", b"") for message in messages)
    parsed = json.loads(body)
    assert isinstance(parsed, dict)
    return cast(dict[str, Any], parsed)


def test_chunked_v1_json_body_is_rejected_without_content_length(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[dict[str, object]] = []

    async def downstream(_scope: Scope, receive: Receive, _send: Send) -> None:
        await receive()
        await receive()
        raise AssertionError("Oversized body reached downstream request parsing.")

    monkeypatch.setattr(
        "modelops.serving.request_size.write_audit_event",
        lambda **kwargs: events.append(kwargs),
    )
    middleware = JSONBodySizeLimitMiddleware(downstream, max_bytes_provider=lambda: 10)

    messages = _invoke(middleware, _scope(), [b'{"value":', b"1234567890}"])

    assert messages[0]["type"] == "http.response.start"
    assert messages[0]["status"] == 413
    assert _response_body(messages)["detail"]["error_code"] == ApiErrorCode.PAYLOAD_TOO_LARGE
    assert events == [
        {
            "event_type": "PAYLOAD_REJECTED",
            "actor_key": None,
            "route": "/v1/predictions",
            "method": "POST",
            "status": "failed",
            "reason": "JSON request body exceeds the configured size limit.",
            "metadata": {"limit_bytes": 10},
        }
    ]


def test_content_length_rejection_does_not_call_downstream() -> None:
    called = False

    async def downstream(_scope: Scope, _receive: Receive, _send: Send) -> None:
        nonlocal called
        called = True

    middleware = JSONBodySizeLimitMiddleware(downstream, max_bytes_provider=lambda: 10)

    messages = _invoke(middleware, _scope(content_length=11), [])

    assert called is False
    assert messages[0]["status"] == 413


def test_non_v1_json_requests_are_not_subject_to_product_api_size_limit() -> None:
    received: list[bytes] = []

    async def downstream(_scope: Scope, receive: Receive, send: Send) -> None:
        message = await receive()
        received.append(message.get("body", b""))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"{}"})

    middleware = JSONBodySizeLimitMiddleware(downstream, max_bytes_provider=lambda: 1)

    messages = _invoke(middleware, _scope(path="/predict"), [b"{}"])

    assert messages[0]["status"] == 200
    assert received == [b"{}"]

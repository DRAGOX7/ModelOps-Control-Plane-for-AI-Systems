"""Safe request, job, and trace correlation context."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from uuid import uuid4

_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_TRACE_ID = re.compile(r"^[0-9a-f]{32}$")
_SPAN_ID = re.compile(r"^[0-9a-f]{16}$")


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    span_id: str
    parent_span_id: str | None = None


@dataclass(frozen=True)
class CorrelationContext:
    request_id: str
    correlation_id: str
    trace: TraceContext


_CURRENT: ContextVar[CorrelationContext | None] = ContextVar("modelops_correlation", default=None)


def _safe(value: str | None) -> str | None:
    return value if value and _SAFE_ID.fullmatch(value) else None


def parse_traceparent(value: str | None) -> TraceContext | None:
    if not value:
        return None
    parts = value.split("-")
    if len(parts) != 4 or not _TRACE_ID.fullmatch(parts[1]) or not _SPAN_ID.fullmatch(parts[2]):
        return None
    return TraceContext(trace_id=parts[1], span_id=parts[2])


def new_context(
    *,
    request_id: str | None = None,
    correlation_id: str | None = None,
    traceparent: str | None = None,
) -> CorrelationContext:
    request = _safe(request_id) or str(uuid4())
    correlation = _safe(correlation_id) or str(uuid4())
    incoming = parse_traceparent(traceparent)
    trace = incoming or TraceContext(trace_id=uuid4().hex, span_id=uuid4().hex[:16])
    return CorrelationContext(request, correlation, trace)


def get_context() -> CorrelationContext | None:
    return _CURRENT.get()


def set_context(context: CorrelationContext) -> Token[CorrelationContext | None]:
    return _CURRENT.set(context)


def reset_context(token: Token[CorrelationContext | None]) -> None:
    _CURRENT.reset(token)


@contextmanager
def correlation_scope(fields: dict[str, object] | None) -> Iterator[None]:
    if not fields:
        yield
        return
    trace_id = fields.get("trace_id")
    traceparent = None
    if isinstance(trace_id, str) and _TRACE_ID.fullmatch(trace_id):
        span_id = fields.get("span_id")
        safe_span = (
            span_id
            if isinstance(span_id, str) and _SPAN_ID.fullmatch(span_id)
            else uuid4().hex[:16]
        )
        traceparent = f"00-{trace_id}-{safe_span}-01"
    context = new_context(
        request_id=str(fields.get("request_id")) if fields.get("request_id") else None,
        correlation_id=str(fields.get("correlation_id")) if fields.get("correlation_id") else None,
        traceparent=traceparent,
    )
    token = set_context(context)
    try:
        yield
    finally:
        reset_context(token)


def correlation_fields() -> dict[str, str]:
    context = get_context()
    if context is None:
        return {}
    fields = {
        "request_id": context.request_id,
        "correlation_id": context.correlation_id,
        "trace_id": context.trace.trace_id,
        "span_id": context.trace.span_id,
    }
    if context.trace.parent_span_id:
        fields["parent_span_id"] = context.trace.parent_span_id
    return fields

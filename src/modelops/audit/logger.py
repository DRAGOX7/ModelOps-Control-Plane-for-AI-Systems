from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from modelops.core.config import get_settings


def hash_actor_key(actor_key: str) -> str:
    digest = hashlib.sha256(actor_key.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:16]}"


def _json_safe_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if metadata is None:
        return {}

    return cast(dict[str, Any], json.loads(json.dumps(metadata, default=str)))


def build_audit_event(
    *,
    event_type: str,
    actor_type: str = "api_key",
    actor_key: str | None = None,
    actor_key_label: str | None = None,
    route: str | None = None,
    method: str | None = None,
    status: str | None = None,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    event: dict[str, Any] = {
        "event_id": str(uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "actor_type": actor_type,
        "actor_key_hash": hash_actor_key(actor_key) if actor_key else None,
        "actor_key_label": actor_key_label,
        "route": route,
        "method": method,
        "status": status,
        "reason": reason,
        "metadata": _json_safe_metadata(metadata),
    }
    return event


def write_audit_event(
    *,
    event_type: str,
    actor_type: str = "api_key",
    actor_key: str | None = None,
    actor_key_label: str | None = None,
    route: str | None = None,
    method: str | None = None,
    status: str | None = None,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    settings = get_settings()
    if not settings.modelops_audit_log_enabled:
        return

    try:
        audit_path = Path(settings.modelops_audit_log_path)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        event = build_audit_event(
            event_type=event_type,
            actor_type=actor_type,
            actor_key=actor_key,
            actor_key_label=actor_key_label,
            route=route,
            method=method,
            status=status,
            reason=reason,
            metadata=metadata,
        )
        with audit_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(event, sort_keys=True) + "\n")
    except Exception:
        return


def read_recent_audit_events(limit: int = 50) -> list[dict[str, Any]]:
    settings = get_settings()
    audit_path = Path(settings.modelops_audit_log_path)

    if limit <= 0 or not audit_path.exists():
        return []

    try:
        lines = audit_path.read_text(encoding="utf-8").splitlines()
    except Exception:
        return []

    events: list[dict[str, Any]] = []
    for line in reversed(lines):
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
        if len(events) >= limit:
            break

    return events

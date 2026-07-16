from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, cast
from uuid import uuid4

from modelops.core.config import get_settings
from modelops.core.correlation import correlation_fields

logger = logging.getLogger(__name__)
_AUDIT_LOG_LOCK = Lock()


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
    event.update(correlation_fields())
    return event


def _rotated_audit_path(audit_path: Path, rotation_index: int) -> Path:
    return audit_path.with_name(f"{audit_path.name}.{rotation_index}")


def _audit_log_paths(audit_path: Path, backup_count: int) -> Iterable[Path]:
    yield audit_path
    for rotation_index in range(1, backup_count + 1):
        yield _rotated_audit_path(audit_path, rotation_index)


def _rotate_audit_log(audit_path: Path, backup_count: int) -> None:
    oldest_backup = _rotated_audit_path(audit_path, backup_count)
    if oldest_backup.exists():
        oldest_backup.unlink()

    for rotation_index in range(backup_count - 1, 0, -1):
        source = _rotated_audit_path(audit_path, rotation_index)
        if source.exists():
            source.replace(_rotated_audit_path(audit_path, rotation_index + 1))

    if audit_path.exists():
        audit_path.replace(_rotated_audit_path(audit_path, 1))


def _should_rotate_audit_log(audit_path: Path, incoming_line: str, max_bytes: int) -> bool:
    if not audit_path.exists():
        return False

    current_size = audit_path.stat().st_size
    if current_size == 0:
        return False

    incoming_size = len(incoming_line.encode("utf-8"))
    return current_size + incoming_size > max_bytes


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
        line = json.dumps(event, sort_keys=True) + "\n"

        with _AUDIT_LOG_LOCK:
            audit_path.parent.mkdir(parents=True, exist_ok=True)
            if _should_rotate_audit_log(
                audit_path=audit_path,
                incoming_line=line,
                max_bytes=settings.modelops_audit_log_max_bytes,
            ):
                _rotate_audit_log(
                    audit_path=audit_path,
                    backup_count=settings.modelops_audit_log_backup_count,
                )

            with audit_path.open("a", encoding="utf-8") as file:
                file.write(line)
    except Exception:
        logger.warning("Failed to write audit event.", exc_info=True)
        return


def read_recent_audit_events(limit: int = 50) -> list[dict[str, Any]]:
    settings = get_settings()
    audit_path = Path(settings.modelops_audit_log_path)

    if limit <= 0:
        return []

    events: list[dict[str, Any]] = []
    for path in _audit_log_paths(audit_path, settings.modelops_audit_log_backup_count):
        if not path.exists():
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as exc:
            logger.warning("Skipping unreadable audit log file %s: %s", path, exc)
            continue

        for line in lines:
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    events.sort(
        key=lambda event: str(event.get("timestamp_utc", "")),
        reverse=True,
    )

    return events[:limit]

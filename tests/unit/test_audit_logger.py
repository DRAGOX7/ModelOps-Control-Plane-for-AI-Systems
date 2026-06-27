from __future__ import annotations

import json
from pathlib import Path

import pytest

from modelops.audit.logger import (
    hash_actor_key,
    read_recent_audit_events,
    write_audit_event,
)
from modelops.core.config import get_settings


def test_write_audit_event_appends_jsonl_without_raw_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    get_settings.cache_clear()

    write_audit_event(
        event_type="AUTH_FAILED",
        actor_type="api_key",
        actor_key="raw-secret-key",
        route="/v1/predictions",
        method="POST",
        status="failed",
        reason="Missing or invalid API key.",
    )

    lines = audit_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1

    event = json.loads(lines[0])
    assert event["event_type"] == "AUTH_FAILED"
    assert event["actor_key_hash"] == hash_actor_key("raw-secret-key")
    assert "raw-secret-key" not in lines[0]
    assert event["route"] == "/v1/predictions"
    assert event["method"] == "POST"
    assert event["status"] == "failed"


def test_audit_logging_disabled_does_not_write(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "false")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    get_settings.cache_clear()

    write_audit_event(
        event_type="MODEL_RELOAD_REQUESTED",
        actor_type="api_key",
        actor_key="admin-key",
        route="/v1/models/reload",
        method="POST",
        status="requested",
    )

    assert not audit_path.exists()


def test_read_recent_audit_events_returns_newest_events(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    get_settings.cache_clear()

    for index in range(3):
        write_audit_event(
            event_type="MODEL_RELOAD_SUCCEEDED",
            actor_type="api_key",
            actor_key=f"admin-key-{index}",
            route="/v1/models/reload",
            method="POST",
            status="succeeded",
            metadata={"index": index},
        )

    events = read_recent_audit_events(limit=2)

    assert [event["metadata"]["index"] for event in events] == [2, 1]

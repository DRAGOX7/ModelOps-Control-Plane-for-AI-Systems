from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from modelops.audit.logger import (
    hash_actor_key,
    read_recent_audit_events,
    write_audit_event,
)
from modelops.core.config import get_settings


def configure_audit_rotation(
    monkeypatch: pytest.MonkeyPatch,
    audit_path: Path,
    *,
    max_bytes: int = 700,
    backup_count: int = 2,
) -> None:
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_MAX_BYTES", str(max_bytes))
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_BACKUP_COUNT", str(backup_count))
    get_settings.cache_clear()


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


def test_audit_log_rotates_and_keeps_newest_event_in_current_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    configure_audit_rotation(monkeypatch, audit_path, max_bytes=700, backup_count=2)

    for index in range(4):
        write_audit_event(
            event_type="MODEL_RELOAD_SUCCEEDED",
            actor_key=f"raw-secret-key-{index}",
            route="/v1/models/reload",
            method="POST",
            status="succeeded",
            metadata={"index": index, "padding": "x" * 120},
        )

    assert audit_path.exists()
    assert audit_path.with_name("audit-log.jsonl.1").exists()
    assert audit_path.with_name("audit-log.jsonl.2").exists()
    assert not audit_path.with_name("audit-log.jsonl.3").exists()

    current_events = [
        json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()
    ]
    rotated_events = [
        json.loads(line)
        for line in audit_path.with_name("audit-log.jsonl.1")
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert current_events[-1]["metadata"]["index"] == 3
    assert rotated_events[-1]["metadata"]["index"] == 2


def test_rotated_audit_files_remain_valid_json_and_do_not_store_raw_keys(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    configure_audit_rotation(monkeypatch, audit_path, max_bytes=700, backup_count=2)

    for index in range(3):
        write_audit_event(
            event_type="AUTH_FAILED",
            actor_key="raw-secret-key",
            route="/v1/predictions",
            method="POST",
            status="failed",
            metadata={"index": index, "padding": "x" * 120},
        )

    for path in sorted(audit_path.parent.glob("audit-log.jsonl*")):
        content = path.read_text(encoding="utf-8")
        assert "raw-secret-key" not in content
        for line in content.splitlines():
            assert json.loads(line)["event_id"]


def test_read_recent_audit_events_includes_rotated_files_newest_first(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    configure_audit_rotation(monkeypatch, audit_path, max_bytes=700, backup_count=3)

    for index in range(5):
        write_audit_event(
            event_type="MODEL_ROLLBACK_SUCCEEDED",
            actor_key=f"admin-key-{index}",
            route="/v1/models/rollback",
            method="POST",
            status="succeeded",
            metadata={"index": index, "padding": "x" * 120},
        )

    events = read_recent_audit_events(limit=4)

    assert [event["metadata"]["index"] for event in events] == [4, 3, 2, 1]


def test_read_recent_audit_events_skips_unreadable_file_and_logs_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    configure_audit_rotation(monkeypatch, audit_path, max_bytes=700, backup_count=1)
    audit_path.parent.mkdir(parents=True)
    audit_path.write_text(
        json.dumps(
            {
                "timestamp_utc": "2026-07-04T12:00:01+00:00",
                "event_type": "MODEL_RELOAD_SUCCEEDED",
                "metadata": {"index": 1},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    unreadable_path = audit_path.with_name("audit-log.jsonl.1")
    unreadable_path.write_text("raw-secret-key should not be logged", encoding="utf-8")
    original_read_text = Path.read_text

    def read_text_with_unreadable_file(self: Path, *args: Any, **kwargs: Any) -> str:
        if self == unreadable_path:
            raise OSError("permission denied for audit file")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text_with_unreadable_file)

    with caplog.at_level(logging.WARNING, logger="modelops.audit.logger"):
        events = read_recent_audit_events(limit=10)

    assert [event["metadata"]["index"] for event in events] == [1]
    assert "Skipping unreadable audit log file" in caplog.text
    assert str(unreadable_path) in caplog.text
    assert "permission denied for audit file" in caplog.text
    assert "raw-secret-key" not in caplog.text


def test_audit_logging_disabled_does_not_create_rotated_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "false")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_MAX_BYTES", "100")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_BACKUP_COUNT", "2")
    get_settings.cache_clear()

    write_audit_event(
        event_type="AUTH_FAILED",
        actor_key="raw-secret-key",
        route="/v1/predictions",
        method="POST",
        status="failed",
    )

    assert not audit_path.parent.exists()


def test_audit_write_failure_does_not_crash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent_file = tmp_path / "audit"
    parent_file.write_text("not a directory", encoding="utf-8")
    audit_path = parent_file / "audit-log.jsonl"
    configure_audit_rotation(monkeypatch, audit_path, max_bytes=100, backup_count=2)

    write_audit_event(
        event_type="MODEL_RELOAD_FAILED",
        actor_key="admin-key",
        route="/v1/models/reload",
        method="POST",
        status="failed",
    )

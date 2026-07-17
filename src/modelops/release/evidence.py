"""Small, dependency-free helpers for collecting release evidence."""

from __future__ import annotations

import hashlib
import json
import platform
import re

# These probes use fixed executable names and no user-controlled arguments.
import subprocess  # nosec B404
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from modelops.release.models import EvidenceItem, EvidenceStatus

SECRET_MARKER_RE = re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*[^\s,}]+")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iso_timestamp(epoch: int | None = None) -> str:
    value = datetime.fromtimestamp(
        epoch if epoch is not None else datetime.now(timezone.utc).timestamp(),
        timezone.utc,
    )
    return value.isoformat().replace("+00:00", "Z")


def redact_text(value: str, root: Path) -> str:
    redacted = value.replace(str(root.resolve()), "<workspace>")
    redacted = redacted.replace(str(root.resolve()).replace("\\", "/"), "<workspace>")
    return SECRET_MARKER_RE.sub(lambda match: match.group(1) + "=[REDACTED]", redacted)


def relative_artifact(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def command_version(command: list[str], root: Path) -> str:
    try:
        # The caller supplies only fixed release-tool version commands.
        result = subprocess.run(  # nosec B603
            command,
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    output = (result.stdout or result.stderr).strip().splitlines()
    return redact_text(output[0] if output else "unavailable", root)


def runtime_metadata(root: Path) -> dict[str, str]:
    return {
        "python": platform.python_version() or sys.version.split()[0],
        "operating_system": platform.platform(aliased=True),
        "docker": command_version(["docker", "--version"], root),
        "compose": command_version(["docker", "compose", "version"], root),
        "host_environment": "local",
    }


def status_item(
    status: EvidenceStatus,
    summary: str,
    *artifacts: str,
) -> EvidenceItem:
    return EvidenceItem(status=status, summary=summary, artifacts=tuple(artifacts))

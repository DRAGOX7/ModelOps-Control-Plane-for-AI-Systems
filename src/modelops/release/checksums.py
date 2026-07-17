"""Release artifact checksum helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checksum_lines(root: Path, *, output: Path) -> list[str]:
    paths = sorted(
        path for path in root.rglob("*") if path.is_file() and path.resolve() != output.resolve()
    )
    return [f"{sha256(path)}  {path.relative_to(root).as_posix()}" for path in paths]

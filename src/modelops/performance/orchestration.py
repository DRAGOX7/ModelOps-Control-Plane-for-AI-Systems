"""Safe orchestration primitives shared by the performance runner and tests."""

from __future__ import annotations

import shutil
from pathlib import Path


def balanced_urls(primary_url: str, secondary_url: str, count: int) -> list[str]:
    """Return deterministic round-robin URLs for an explicit test split."""

    if count < 0:
        raise ValueError("count must not be negative")
    if not primary_url.strip() or not secondary_url.strip():
        raise ValueError("both replica URLs are required")
    return [primary_url if index % 2 == 0 else secondary_url for index in range(count)]


def cleanup_paths(paths: list[Path], *, allowed_root: Path, keep_environment: bool) -> list[Path]:
    """Remove only explicit temporary paths below an allowed root."""

    if keep_environment:
        return []
    root = allowed_root.resolve()
    removed: list[Path] = []
    for path in paths:
        resolved = path.resolve()
        if resolved == root or root not in resolved.parents:
            raise ValueError("refusing to clean a path outside the temporary root")
        if resolved.is_dir():
            shutil.rmtree(resolved)
        elif resolved.exists():
            resolved.unlink()
        removed.append(resolved)
    return removed

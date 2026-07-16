"""File-backed maintenance mode used during controlled deployment changes."""

from __future__ import annotations

from pathlib import Path


def is_maintenance_enabled(path: str | Path) -> bool:
    return Path(path).is_file()


def enter_maintenance(path: str | Path, *, rollback_id: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(f"rollback_id={rollback_id}\n", encoding="utf-8")
    temporary.replace(target)


def exit_maintenance(path: str | Path) -> None:
    target = Path(path)
    if target.exists():
        target.unlink()

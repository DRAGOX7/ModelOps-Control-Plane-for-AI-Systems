"""Validate local Markdown links in README and release documents."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!??\[[^]]*\]\(([^)]+)\)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    files = [args.root / "README.md", *sorted((args.root / "docs").rglob("*.md"))]
    errors: list[str] = []
    for source in files:
        if not source.is_file():
            continue
        for match in LINK_RE.finditer(source.read_text(encoding="utf-8")):
            target = match.group(1).split("#", 1)[0].strip().strip("<>")
            if not target or target.startswith(("http://", "https://", "mailto:", "app://")):
                continue
            path = (source.parent / unquote(target)).resolve()
            try:
                path.relative_to(args.root.resolve())
            except ValueError:
                errors.append(f"{source}: link escapes repository: {target}")
                continue
            if not path.exists():
                errors.append(f"{source.relative_to(args.root)}: missing link target {target}")
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("Markdown link validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

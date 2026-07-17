"""Generate or verify deterministic SHA-256 checksums for release artifacts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modelops.release.checksums import sha256  # noqa: E402

SECRET_PARTS = {".env", ".age", ".enc", "secrets", ".git"}


def _safe(path: Path) -> bool:
    return not any(part.lower() in SECRET_PARTS for part in path.parts)


def _verify(root: Path, checksum_file: Path) -> list[str]:
    errors: list[str] = []
    pattern = re.compile(r"^([a-f0-9]{64})  (.+)$")
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        match = pattern.fullmatch(line)
        if not match:
            errors.append(f"invalid checksum line: {line}")
            continue
        path = root / match.group(2)
        if not _safe(path) or not path.is_file():
            errors.append(f"missing or unsafe artifact: {match.group(2)}")
        elif sha256(path) != match.group(1):
            errors.append(f"checksum mismatch: {match.group(2)}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    root = (ROOT / args.root).resolve() if not args.root.is_absolute() else args.root.resolve()
    output = args.output or root / "SHA256SUMS"
    if not output.is_absolute():
        output = (ROOT / output).resolve()
    if args.verify:
        if not output.is_file():
            print(f"Missing checksum file: {output}", file=sys.stderr)
            return 1
        errors = _verify(root, output)
        if errors:
            for error in errors:
                print(f"FAIL: {error}")
            return 1
        print(f"Verified checksums in {output}")
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        line
        for path in sorted(root.rglob("*"))
        if path.is_file() and _safe(path)
        for line in [f"{sha256(path)}  {path.relative_to(root).as_posix()}"]
        if path.resolve() != output.resolve()
    ]
    output.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    print(f"Wrote {output} with {len(lines)} entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

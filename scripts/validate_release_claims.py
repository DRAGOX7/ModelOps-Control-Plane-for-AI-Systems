"""Find unqualified production claims in README and release documents."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = (
    "production-ready",
    "highly available",
    "zero-downtime",
    "fully secure",
    "enterprise-grade",
    "cloud-native production",
    "kubernetes deployed",
    "real staging verified",
    "unlimited scale",
)
QUALIFIERS = re.compile(r"\b(not|no|without|pending|deferred|does not|cannot|never)\b", re.I)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    files = [args.root / "README.md", *sorted((args.root / "docs" / "releases").glob("*.md"))]
    findings: list[str] = []
    for path in files:
        if not path.is_file():
            continue
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            lowered = line.lower()
            for phrase in FORBIDDEN:
                if phrase in lowered and not QUALIFIERS.search(line):
                    findings.append(f"{path.relative_to(args.root)}:{line_number}: {phrase}")
    if findings:
        for finding in findings:
            print(f"FAIL: {finding}")
        return 1
    print("Release claims validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

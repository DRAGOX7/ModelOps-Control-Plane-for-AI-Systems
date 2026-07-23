"""Validate a generated release evidence manifest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modelops.release.validation import validate_evidence  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--version", default="0.4.1")
    args = parser.parse_args()
    try:
        evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"Unable to read evidence: {exc}", file=sys.stderr)
        return 1
    if not isinstance(evidence, dict):
        print("Evidence root must be a JSON object.", file=sys.stderr)
        return 1
    errors = validate_evidence(evidence, expected_version=args.version, root=ROOT)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("Release evidence validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

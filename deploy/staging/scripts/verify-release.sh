#!/usr/bin/env bash
set -euo pipefail

release_path=""
for arg in "$@"; do
  case "$arg" in
    --release=*) release_path="${arg#*=}" ;;
    *) echo "Usage: $0 --release=PATH" >&2; exit 2 ;;
  esac
done
[[ -f "$release_path" ]] || { echo "release metadata is required" >&2; exit 2; }
python3 - "$release_path" <<'PY'
import json
import pathlib
import sys

data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
required = ("release_id", "image_digest", "application_version", "verification_result")
missing = [key for key in required if not data.get(key)]
if missing:
    raise SystemExit("release metadata is incomplete: " + ", ".join(missing))
if "@sha256:" not in str(data["image_digest"]):
    raise SystemExit("release image must be digest pinned")
print("release metadata verified")
PY

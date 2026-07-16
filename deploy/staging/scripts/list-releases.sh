#!/usr/bin/env bash
set -euo pipefail

release_dir="${MODELOPS_RELEASE_METADATA_DIR:-reports/deployments/releases}"
if [[ ! -d "$release_dir" ]]; then
  echo "[]"
  exit 0
fi
python3 - "$release_dir" <<'PY'
import json
import pathlib
import sys

items = []
for path in sorted(pathlib.Path(sys.argv[1]).glob("*.json")):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        continue
    items.append({key: data.get(key) for key in ("release_id", "application_version", "deployment_timestamp", "rollback_eligibility")})
items.sort(key=lambda item: (str(item.get("deployment_timestamp", "")), str(item.get("release_id", ""))), reverse=True)
print(json.dumps(items, sort_keys=True))
PY

#!/usr/bin/env bash
set -euo pipefail

target_release=""
reason=""
output_path=""
dry_run=false
for arg in "$@"; do
  case "$arg" in
    --target-release=*) target_release="${arg#*=}" ;;
    --reason=*) reason="${arg#*=}" ;;
    --output=*) output_path="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    *) echo "Usage: $0 --target-release=PATH --reason=TEXT [--output=PATH] [--dry-run]" >&2; exit 2 ;;
  esac
done
[[ -f "$target_release" ]] || { echo "target release metadata is required" >&2; exit 2; }
[[ -n "${reason//[[:space:]]/}" ]] || { echo "rollback reason is required" >&2; exit 2; }
python3 - "$target_release" "$reason" "$output_path" "$dry_run" <<'PY'
import hashlib
import json
import pathlib
import sys
import uuid

source, reason, output, dry_run = sys.argv[1:]
target = json.loads(pathlib.Path(source).read_text(encoding="utf-8"))
image = str(target.get("image_digest", ""))
if not image or image == "latest" or "@sha256:" not in image:
    raise SystemExit("target release must include a digest-pinned image")
payload = {
    "rollback_id": str(uuid.uuid4()),
    "target_release_id": target.get("release_id"),
    "target_release_path": str(pathlib.Path(source).resolve()),
    "reason": reason.strip(),
    "status": "rollback_planned",
    "dry_run": dry_run == "true",
}
payload["plan_fingerprint"] = hashlib.sha256(
    json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
).hexdigest()
if output and dry_run != "true":
    path = pathlib.Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps({"rollback_id": payload["rollback_id"], "target_release_id": payload["target_release_id"], "status": payload["status"], "dry_run": payload["dry_run"]}, sort_keys=True))
PY

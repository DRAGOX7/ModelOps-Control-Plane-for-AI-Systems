#!/usr/bin/env bash
set -euo pipefail

plan_path=""
approval_principal=""
dry_run=false
for arg in "$@"; do
  case "$arg" in
    --plan=*) plan_path="${arg#*=}" ;;
    --approval-principal=*) approval_principal="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    *) echo "Usage: $0 --plan=PATH --approval-principal=ID [--dry-run]" >&2; exit 2 ;;
  esac
done
[[ -f "$plan_path" ]] || { echo "rollback plan is required" >&2; exit 2; }
[[ -n "${approval_principal//[[:space:]]/}" ]] || { echo "independent approval is required" >&2; exit 2; }
python3 - "$plan_path" "$approval_principal" "$dry_run" <<'PY'
import json
import pathlib
import sys

plan = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
approval, dry_run = sys.argv[2:]
if approval == plan.get("requester_identity"):
    raise SystemExit("separation of duties rejected: requester cannot approve the same rollback")
if dry_run == "true":
    print(json.dumps({"status": "rollback_planned", "mutation": "none"}, sort_keys=True))
    raise SystemExit(0)
print(json.dumps({"status": "manual_intervention_required", "reason": "Use the protected deployment job or approved workflow to apply infrastructure changes."}, sort_keys=True))
PY

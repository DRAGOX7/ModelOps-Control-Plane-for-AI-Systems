#!/usr/bin/env bash
set -euo pipefail

release_path=""
dry_run=false
keep_failed=false
for arg in "$@"; do
  case "$arg" in
    --env-file=*) MODELOPS_ENV_FILE="${arg#*=}" ;;
    --release-path=*) release_path="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    --keep-failed-stack) keep_failed=true ;;
    *) echo "Usage: $0 [--env-file=PATH] --release-path=PATH [--dry-run] [--keep-failed-stack]" >&2; exit 2 ;;
  esac
done
[[ -n "$release_path" ]] || { echo "--release-path is required; rollback target must be explicit." >&2; exit 2; }
# shellcheck disable=SC1091
source "$(dirname "$0")/common.sh"
load_env
require_cmd docker
require_cmd python3
[[ -f "$release_path" ]] || die "release metadata not found: $release_path"
readarray -t release_values < <(python3 - "$release_path" <<'PY'
import json
import sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
print(data.get("image_tag", ""))
print(data.get("git_sha", "unknown"))
PY
)
image_digest="${release_values[0]}"
git_sha="${release_values[1]}"
[[ -n "$image_digest" ]] || die "rollback metadata has no image reference"
if [[ "$dry_run" == true ]]; then
  log "DRY RUN: would restore API image reference for git SHA $git_sha and preserve database state."
  exit 0
fi
export MODELOPS_API_IMAGE="$image_digest"
compose config >/dev/null
compose up -d api proxy
"$STAGING_ROOT/scripts/verify.sh" --env-file="$ENV_FILE" --base-url="https://${MODELOPS_PUBLIC_HOSTNAME}" --skip-tls
log "Rollback verification passed for target git SHA $git_sha. No database rollback was attempted."
[[ "$keep_failed" == true ]] || true

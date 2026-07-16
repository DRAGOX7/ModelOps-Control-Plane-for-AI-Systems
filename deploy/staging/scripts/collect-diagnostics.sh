#!/usr/bin/env bash
set -euo pipefail

output_dir=""
for arg in "$@"; do
  case "$arg" in
    --env-file=*) MODELOPS_ENV_FILE="${arg#*=}" ;;
    --output-dir=*) output_dir="${arg#*=}" ;;
    *) echo "Usage: $0 [--env-file=PATH] [--output-dir=DIR]" >&2; exit 2 ;;
  esac
done
# shellcheck disable=SC1091
source "$(dirname "$0")/common.sh"
load_env
require_cmd docker
output_dir="${output_dir:-$STAGING_ROOT/runtime/diagnostics}"
archive_dir="$output_dir/modelops-staging-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$archive_dir"
compose ps > "$archive_dir/compose-ps.txt" 2>&1 || true
compose ps --format json > "$archive_dir/compose-health.json" 2>&1 || true
compose logs --no-color --tail=200 api mlflow postgres minio prometheus grafana \
  | sed -E 's/(X-API-Key:|Authorization: Bearer|MODELOPS_[A-Z0-9_]*(KEY|PASSWORD|SECRET|TOKEN)=)[^[:space:]]*/\1[REDACTED]/gi' \
  > "$archive_dir/logs-redacted.txt" || true
df -h > "$archive_dir/disk.txt"
curl --fail --silent --show-error http://127.0.0.1:8000/v1/health/ready \
  > "$archive_dir/api-readiness.json" 2>&1 || true
tar -czf "$archive_dir.tar.gz" -C "$output_dir" "$(basename "$archive_dir")"
if tar -tzf "$archive_dir.tar.gz" | grep -E '(^|/)(\.env|secrets/|.*\.key|.*\.pem)' >/dev/null; then
  rm -f "$archive_dir.tar.gz"
  rm -rf "$archive_dir"
  die "diagnostics archive contains a forbidden secret or key path"
fi
rm -rf "$archive_dir"
log "Diagnostics archive created: $archive_dir.tar.gz"

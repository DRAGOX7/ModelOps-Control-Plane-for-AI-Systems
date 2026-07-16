#!/usr/bin/env bash
set -euo pipefail

backup_path=""
for arg in "$@"; do
  case "$arg" in
    --backup-path=*) backup_path="${arg#*=}" ;;
    *) echo "Usage: $0 --backup-path=PATH" >&2; exit 2 ;;
  esac
done
[[ -n "$backup_path" ]] || { echo "--backup-path is required." >&2; exit 2; }
# shellcheck disable=SC1091
source "$(dirname "$0")/common.sh"
require_cmd python3
verify_manifest "$backup_path"
gzip -t "$backup_path/postgres/mlflow.sql.gz"
[[ -d "$backup_path/minio/mlflow-artifacts" ]] || die "MinIO artifact backup is missing"
log "Restore check passed without changing Docker, PostgreSQL, or MinIO state."

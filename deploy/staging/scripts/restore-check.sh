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
temporary_path=""
cleanup() {
  if [[ -n "$temporary_path" ]]; then
    rm -rf "$temporary_path"
  fi
}
trap cleanup EXIT
if [[ "$backup_path" == *.age ]]; then
  require_cmd age
  temporary_path="$(mktemp -d)"
  age --decrypt "$backup_path" > "$temporary_path/backup.tar.gz"
  tar -xzf "$temporary_path/backup.tar.gz" -C "$temporary_path"
  backup_path="$(find "$temporary_path" -mindepth 1 -maxdepth 1 -type d -print -quit)"
  [[ -n "$backup_path" ]] || die "encrypted backup archive contains no backup directory"
fi
verify_manifest "$backup_path"
gzip -t "$backup_path/postgres/mlflow.sql.gz"
[[ -d "$backup_path/minio/mlflow-artifacts" ]] || die "MinIO artifact backup is missing"
log "Restore check passed without changing Docker, PostgreSQL, or MinIO state."

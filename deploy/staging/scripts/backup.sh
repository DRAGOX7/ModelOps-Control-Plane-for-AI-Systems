#!/usr/bin/env bash
set -euo pipefail

dry_run=false
output_dir=""
encrypt=false
age_recipient="${MODELOPS_BACKUP_AGE_RECIPIENT:-}"
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --env-file=*) MODELOPS_ENV_FILE="${arg#*=}" ;;
    --output-dir=*) output_dir="${arg#*=}" ;;
    --encrypt) encrypt=true ;;
    --age-recipient=*) age_recipient="${arg#*=}" ;;
    *) echo "Usage: $0 [--env-file=PATH] [--output-dir=DIR] [--dry-run] [--encrypt] [--age-recipient=RECIPIENT]" >&2; exit 2 ;;
  esac
done
# shellcheck disable=SC1091
source "$(dirname "$0")/common.sh"
load_env
require_cmd docker
require_cmd python3
output_dir="${output_dir:-${MODELOPS_BACKUP_DIR:-$STAGING_ROOT/../../backups}}"
backup_path="$output_dir/modelops-staging-$(date -u +%Y%m%dT%H%M%SZ)"
if [[ "$dry_run" == true ]]; then
  log "DRY RUN: would create $backup_path with PostgreSQL, MinIO artifacts, audit logs, and batch reports."
  log "DRY RUN: .env files, keys, passwords, source code, and Docker volumes are excluded."
  exit 0
fi
if [[ "$encrypt" == true ]]; then
  require_cmd age
  [[ -n "$age_recipient" ]] || die "--age-recipient or MODELOPS_BACKUP_AGE_RECIPIENT is required with --encrypt"
fi
mkdir -p "$backup_path/postgres" "$backup_path/minio" "$backup_path/reports"
compose exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=plain \
  | gzip -c > "$backup_path/postgres/mlflow.sql.gz"
compose cp minio:/data/mlflow-artifacts "$backup_path/minio/mlflow-artifacts"
for subdir in audit batch_predictions; do
  source_dir="${MODELOPS_REPORTS_DIR:-$STAGING_ROOT/runtime/reports}/$subdir"
  if [[ -d "$source_dir" ]]; then
    mkdir -p "$backup_path/reports/$subdir"
    cp -a "$source_dir/." "$backup_path/reports/$subdir/"
  fi
done
BACKUP_PATH="$backup_path" python3 - <<'PY'
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

root = Path(os.environ["BACKUP_PATH"])
files = []
for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "manifest.json"):
    data = path.read_bytes()
    files.append({
        "path": path.relative_to(root).as_posix(),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    })
manifest = {
    "format_version": 1,
    "created_at": datetime.now(timezone.utc).isoformat(),
    "files": files,
    "excluded": [".env*", "API keys", "passwords", "source code", "Docker volumes"],
}
(root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY
verify_manifest "$backup_path"
if [[ "$encrypt" == true ]]; then
  archive="$backup_path.tar.gz"
  tar -czf "$archive" -C "$(dirname "$backup_path")" "$(basename "$backup_path")"
  age -r "$age_recipient" -o "$archive.age" "$archive"
  rm -f "$archive"
  rm -rf "$backup_path"
  log "Encrypted backup complete: $archive.age (plaintext backup directory removed)."
else
  log "Backup complete: $backup_path"
fi

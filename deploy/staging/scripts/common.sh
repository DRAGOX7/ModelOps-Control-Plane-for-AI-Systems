#!/usr/bin/env bash
set -euo pipefail

STAGING_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="$(cd "$STAGING_ROOT/../.." && pwd)"
ENV_FILE="${MODELOPS_ENV_FILE:-$STAGING_ROOT/.env.staging}"
COMPOSE_FILE="$STAGING_ROOT/docker-compose.staging.yml"

log() { printf '[modelops-staging] %s\n' "$*"; }
die() { printf '[modelops-staging] ERROR: %s\n' "$*" >&2; exit 1; }

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "required command is missing: $1"
}

load_env() {
  [[ -f "$ENV_FILE" ]] || die "environment file not found: $ENV_FILE"
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
}

secure_env_file() {
  [[ -f "$ENV_FILE" ]] || die "environment file not found: $ENV_FILE"
  chmod 600 "$ENV_FILE"
  if grep -Eq '(^|_)(API_KEY|ADMIN_API_KEY|PASSWORD|SECRET|TOKEN)=' "$ENV_FILE" \
    && grep -Eq 'change-me|replace-with|example\.com' "$ENV_FILE"; then
    die "environment file still contains placeholder credentials"
  fi
}

compose() {
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

sha256_file() {
  sha256sum "$1" | awk '{print $1}'
}

verify_manifest() {
  local backup_path="$1"
  local manifest="$backup_path/manifest.json"
  [[ -f "$manifest" ]] || die "manifest not found: $manifest"
  python3 - "$backup_path" "$manifest" <<'PY'
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1]).resolve()
manifest = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
for item in manifest.get("files", []):
    rel = pathlib.PurePosixPath(item["path"])
    if rel.is_absolute() or ".." in rel.parts:
        raise SystemExit(f"unsafe manifest path: {rel}")
    path = (root / pathlib.Path(*rel.parts)).resolve()
    if root not in path.parents and path != root:
        raise SystemExit(f"manifest path escapes backup: {rel}")
    if not path.is_file():
        raise SystemExit(f"missing backup file: {rel}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != item["sha256"]:
        raise SystemExit(f"checksum mismatch: {rel}")
print("Backup manifest and checksums verified.")
PY
}

assert_isolated_volume_prefix() {
  local prefix="${MODELOPS_VOLUME_PREFIX:-}"
  [[ -n "$prefix" ]] || die "MODELOPS_VOLUME_PREFIX is required"
  [[ "$prefix" != modelops_* ]] || die "refusing normal ModelOps volume prefix"
}

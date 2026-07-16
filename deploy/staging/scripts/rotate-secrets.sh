#!/usr/bin/env bash
set -euo pipefail

staging_root="$(cd "$(dirname "$0")/.." && pwd)"
secret_dir="${MODELOPS_SECRET_DIR:-/opt/modelops/secrets}"
env_file="${MODELOPS_ENV_FILE:-$staging_root/.env.staging}"
for arg in "$@"; do
  case "$arg" in
    --secret-dir=*) secret_dir="${arg#*=}" ;;
    --env-file=*) env_file="${arg#*=}" ;;
    --dry-run) exec "$staging_root/scripts/generate-secrets.sh" --secret-dir="$secret_dir" --output="$env_file" --rotate --force --dry-run ;;
    *) echo "Usage: $0 [--secret-dir=PATH] [--env-file=PATH] [--dry-run]" >&2; exit 2 ;;
  esac
done

echo "Rotating API, application database, MinIO service, Grafana, and backup secrets."
echo "A backup is taken before replacement when the staging stack is running."
"$staging_root/scripts/generate-secrets.sh" --secret-dir="$secret_dir" --output="$env_file" --rotate --force
"$staging_root/scripts/validate-secrets.sh" --secret-dir="$secret_dir"
echo "Restart the staging stack and run verify.sh before retiring any old credentials."

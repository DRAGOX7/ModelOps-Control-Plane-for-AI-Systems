#!/usr/bin/env bash
set -euo pipefail

output="$(cd "$(dirname "$0")/.." && pwd)/.env.staging"
dry_run=false
force=false
for arg in "$@"; do
  case "$arg" in
    --output=*) output="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    --force) force=true ;;
    *) echo "Usage: $0 [--output=PATH] [--dry-run] [--force]" >&2; exit 2 ;;
  esac
done
command -v openssl >/dev/null || { echo "openssl is required." >&2; exit 1; }
if [[ -e "$output" && "$force" != true ]]; then
  echo "Refusing to overwrite existing env file; use --force explicitly." >&2
  exit 1
fi
if [[ "$dry_run" == true ]]; then
  echo "DRY RUN: would create a 0600 environment file at $output without printing secret values."
  exit 0
fi
template="$(cd "$(dirname "$0")/.." && pwd)/.env.staging.example"
[[ -f "$template" ]] || { echo "Template not found: $template" >&2; exit 1; }
mkdir -p "$(dirname "$output")"
api_key="$(openssl rand -hex 32)"
admin_key="$(openssl rand -hex 32)"
postgres_user="modelops_$(openssl rand -hex 6)"
postgres_password="$(openssl rand -hex 24)"
minio_user="modelops_$(openssl rand -hex 6)"
minio_password="$(openssl rand -hex 24)"
grafana_password="$(openssl rand -hex 24)"
sed -e "s/^MODELOPS_API_KEY=.*/MODELOPS_API_KEY=$api_key/" \
    -e "s/^MODELOPS_ADMIN_API_KEY=.*/MODELOPS_ADMIN_API_KEY=$admin_key/" \
    -e "s/^MODELOPS_VERIFY_API_KEY=.*/MODELOPS_VERIFY_API_KEY=$api_key/" \
    -e "s/^MODELOPS_VERIFY_ADMIN_API_KEY=.*/MODELOPS_VERIFY_ADMIN_API_KEY=$admin_key/" \
    -e "s/^POSTGRES_USER=.*/POSTGRES_USER=$postgres_user/" \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$postgres_password/" \
    -e "s#^MODELOPS_STATE_DATABASE_URL=.*#MODELOPS_STATE_DATABASE_URL=postgresql://$postgres_user:$postgres_password@postgres:5432/mlflow#" \
    -e "s/^MINIO_ROOT_USER=.*/MINIO_ROOT_USER=$minio_user/" \
    -e "s/^MINIO_ROOT_PASSWORD=.*/MINIO_ROOT_PASSWORD=$minio_password/" \
    -e "s/^AWS_ACCESS_KEY_ID=.*/AWS_ACCESS_KEY_ID=$minio_user/" \
    -e "s/^AWS_SECRET_ACCESS_KEY=.*/AWS_SECRET_ACCESS_KEY=$minio_password/" \
    -e "s/^GRAFANA_ADMIN_PASSWORD=.*/GRAFANA_ADMIN_PASSWORD=$grafana_password/" \
    "$template" > "$output"
chmod 600 "$output"
echo "Generated staging environment file: $output (secret values were not printed)."

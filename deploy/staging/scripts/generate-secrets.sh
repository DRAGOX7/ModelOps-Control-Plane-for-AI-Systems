#!/usr/bin/env bash
set -euo pipefail

staging_root="$(cd "$(dirname "$0")/.." && pwd)"
output="$staging_root/.env.staging"
secret_dir="${MODELOPS_SECRET_DIR:-/opt/modelops/secrets}"
dry_run=false
force=false
rotate=false

for arg in "$@"; do
  case "$arg" in
    --output=*) output="${arg#*=}" ;;
    --secret-dir=*) secret_dir="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    --force) force=true ;;
    --rotate) rotate=true ;;
    *) echo "Usage: $0 [--output=PATH] [--secret-dir=PATH] [--dry-run] [--force] [--rotate]" >&2; exit 2 ;;
  esac
done

command -v openssl >/dev/null || { echo "openssl is required." >&2; exit 1; }
[[ "$rotate" != true || "$force" == true ]] || {
  echo "--rotate requires --force; this is an explicit credential-change operation." >&2
  exit 1
}
if [[ -e "$output" && "$force" != true ]]; then
  echo "Refusing to overwrite existing env file; use --force explicitly." >&2
  exit 1
fi
if [[ "$dry_run" == true ]]; then
  echo "DRY RUN: would create a 0600 non-secret env file at $output."
  echo "DRY RUN: would create restrictive secret files under $secret_dir."
  exit 0
fi

template="$staging_root/.env.staging.example"
[[ -f "$template" ]] || { echo "Template not found: $template" >&2; exit 1; }
if [[ "$rotate" == true ]] && command -v docker >/dev/null 2>&1 && [[ -f "$output" ]]; then
  if docker compose --env-file "$output" -f "$staging_root/docker-compose.staging.yml" ps -q 2>/dev/null | grep -q .; then
    "$staging_root/scripts/backup.sh" --env-file="$output"
  fi
fi

umask 077
mkdir -p "$secret_dir"
chmod 700 "$secret_dir"
write_secret() {
  local name="$1" value="$2" temporary
  temporary="$(mktemp "$secret_dir/.${name}.XXXXXX")"
  chmod 600 "$temporary"
  printf '%s\n' "$value" > "$temporary"
  mv -f "$temporary" "$secret_dir/$name"
}

write_secret postgres_password "$(openssl rand -hex 32)"
write_secret state_database_password "$(openssl rand -hex 32)"
write_secret minio_root_user "modelopsroot$(openssl rand -hex 8)"
write_secret minio_root_password "$(openssl rand -hex 32)"
write_secret mlflow_access_key "modelopsmlflow$(openssl rand -hex 8)"
write_secret mlflow_secret_key "$(openssl rand -hex 32)"
write_secret api_access_key "$(openssl rand -hex 32)"
write_secret api_secret_key "$(openssl rand -hex 32)"
write_secret job_artifact_access_key "modelopsjob$(openssl rand -hex 8)"
write_secret job_artifact_secret_key "$(openssl rand -hex 32)"
write_secret grafana_admin_password "$(openssl rand -hex 32)"

temporary_env="$(mktemp "${output}.XXXXXX")"
sed -e "s#^MODELOPS_SECRET_DIR=.*#MODELOPS_SECRET_DIR=$secret_dir#" \
    -e 's#^GRAFANA_ADMIN_USER=.*#GRAFANA_ADMIN_USER=modelops-admin#' \
    "$template" > "$temporary_env"
chmod 600 "$temporary_env"
mv -f "$temporary_env" "$output"
echo "Generated staging configuration and secret files without printing secret values."
echo "Secret directory: $secret_dir"
echo "Rotation mode: $rotate"

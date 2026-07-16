#!/usr/bin/env bash
set -euo pipefail

secret_dir="${MODELOPS_SECRET_DIR:-/opt/modelops/secrets}"
for arg in "$@"; do
  case "$arg" in
    --secret-dir=*) secret_dir="${arg#*=}" ;;
    *) echo "Usage: $0 [--secret-dir=PATH]" >&2; exit 2 ;;
  esac
done

required=(postgres_password state_database_password minio_root_user minio_root_password
  mlflow_access_key mlflow_secret_key api_access_key api_secret_key grafana_admin_password)
required+=(job_artifact_access_key job_artifact_secret_key)
[[ -d "$secret_dir" ]] || { echo "secret directory missing: $secret_dir" >&2; exit 1; }
mode_dir="$(stat -c '%a' "$secret_dir" 2>/dev/null || stat -f '%Lp' "$secret_dir")"
[[ "$mode_dir" == "700" ]] || { echo "secret directory has invalid permissions" >&2; exit 1; }
for name in "${required[@]}"; do
  path="$secret_dir/$name"
  if [[ ! -f "$path" || -L "$path" ]]; then
    printf '%s missing invalid\n' "$name"
    exit 1
  fi
  mode="$(stat -c '%a' "$path" 2>/dev/null || stat -f '%Lp' "$path")"
  value_length="$(wc -c < "$path")"
  minimum_length=24
  case "$name" in
    api_access_key|api_secret_key|job_artifact_access_key|job_artifact_secret_key)
      minimum_length=32
      ;;
  esac
  if [[ "$mode" != "600" || "$value_length" -lt "$minimum_length" ]]; then
    printf '%s present invalid length-or-permissions\n' "$name"
    exit 1
  fi
  printf '%s present valid length=%s\n' "$name" "$value_length"
done

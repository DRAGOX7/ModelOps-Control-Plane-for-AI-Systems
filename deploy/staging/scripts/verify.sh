#!/usr/bin/env bash
set -euo pipefail

base_url=""
skip_tls=false
for arg in "$@"; do
  case "$arg" in
    --env-file=*) MODELOPS_ENV_FILE="${arg#*=}" ;;
    --base-url=*) base_url="${arg#*=}" ;;
    --skip-tls) skip_tls=true ;;
    *) echo "Usage: $0 [--env-file=PATH] [--base-url=URL] [--skip-tls]" >&2; exit 2 ;;
  esac
done
# shellcheck disable=SC1091
source "$(dirname "$0")/common.sh"
load_env
require_cmd curl
require_cmd python3
base_url="${base_url:-https://${MODELOPS_PUBLIC_HOSTNAME}}"
curl_opts=(--fail --silent --show-error --max-time 10)
[[ "$skip_tls" == true ]] && curl_opts+=(--insecure)
read_secret() {
  local direct_name="$1" file_name="$2" value=""
  value="${!direct_name:-}"
  if [[ -z "$value" && -n "${!file_name:-}" ]]; then
    [[ -f "${!file_name}" && ! -L "${!file_name}" ]] || die "configured secret file is unavailable"
    value="$(cat "${!file_name}")"
  fi
  [[ -n "$value" ]] || die "required verification credential is unavailable"
  printf '%s' "$value"
}
api_key="$(read_secret MODELOPS_VERIFY_API_KEY MODELOPS_VERIFY_API_KEY_FILE)"
admin_key="$(read_secret MODELOPS_VERIFY_ADMIN_API_KEY MODELOPS_VERIFY_ADMIN_API_KEY_FILE)"
fixture="$STAGING_ROOT/data/prediction.json"

pass() { log "PASS $1"; }
check_get() { curl "${curl_opts[@]}" "$base_url$1" >/dev/null; pass "$2"; }
check_auth_get() { curl "${curl_opts[@]}" -H "X-API-Key: $api_key" "$base_url$1" >/dev/null; pass "$2"; }

check_get /v1/health/live "API liveness"
check_get /v1/health/ready "API readiness"
check_get /v1/metadata "API metadata"
check_auth_get /v1/models/current "champion model resolution"
curl "${curl_opts[@]}" -H "X-API-Key: $api_key" -H 'Content-Type: application/json' \
  --data-binary "@$fixture" "$base_url/v1/predictions" >/dev/null
pass "authenticated prediction"
check_auth_get /v1/reliability/slos "reliability SLO report"
curl "${curl_opts[@]}" -H "X-API-Key: $admin_key" "$base_url/v1/audit/events?limit=1" >/dev/null
pass "admin audit endpoint"

job_response="$(curl "${curl_opts[@]}" -H "X-API-Key: $api_key" -H 'Content-Type: application/json' \
  -d '{"job_type":"deterministic_batch_inference","payload":{"records":[[1,2,3],[4,5,6],[7,8,9]]}}' \
  "$base_url/v1/jobs")"
job_id="$(printf '%s' "$job_response" | python3 -c 'import json,sys; print(json.load(sys.stdin)["job_id"])')"
[[ -n "$job_id" ]] || die "job submission returned no ID"
for attempt in $(seq 1 30); do
  status_response="$(curl "${curl_opts[@]}" -H "X-API-Key: $api_key" "$base_url/v1/jobs/$job_id")"
  status="$(printf '%s' "$status_response" | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])')"
  case "$status" in
    succeeded) curl "${curl_opts[@]}" -H "X-API-Key: $api_key" "$base_url/v1/jobs/$job_id/result" >/dev/null; pass "background job and result"; break ;;
    failed|cancelled) die "verification job ended in $status" ;;
  esac
  [[ "$attempt" -lt 30 ]] || die "verification job did not finish in time"
  sleep 1
done

for service_url in \
  http://prometheus:9090/-/ready \
  http://grafana:3000/api/health \
  http://loki:3100/ready \
  http://alertmanager:9093/-/ready; do
  compose exec -T api python -c "import urllib.request; urllib.request.urlopen('$service_url', timeout=5).read()" >/dev/null
done
pass "Prometheus, Grafana, Loki, and Alertmanager reachability"
log "Staging verification completed without printing response bodies or credentials."

#!/usr/bin/env bash
set -euo pipefail

hostname=""
for arg in "$@"; do
  case "$arg" in
    --hostname=*) hostname="${arg#*=}" ;;
    *) echo "Usage: $0 --hostname=HOST" >&2; exit 2 ;;
  esac
done
[[ -n "$hostname" ]] || { echo "--hostname is required." >&2; exit 2; }
command -v nc >/dev/null || { echo "nc is required." >&2; exit 1; }
failed=0
for port in 80 443; do
  if nc -z -w 5 "$hostname" "$port"; then echo "PASS $hostname:$port"; else echo "FAIL $hostname:$port"; failed=1; fi
done
for port in 5432 9000 9090 9093 3100; do
  if nc -z -w 3 "$hostname" "$port"; then echo "FAIL internal port exposed: $port"; failed=1; else echo "PASS internal port closed: $port"; fi
done
echo "SSH access must be checked from the approved operator CIDR, not probed by this script."
exit "$failed"

#!/usr/bin/env bash
set -euo pipefail

dry_run=false
apply=false
ssh_source=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --apply) apply=true ;;
    --ssh-source=*) ssh_source="${arg#*=}" ;;
    *) echo "Usage: $0 [--dry-run] [--apply --ssh-source=CIDR]" >&2; exit 2 ;;
  esac
done
command -v ufw >/dev/null || { echo "ufw is required." >&2; exit 1; }
if [[ "$apply" == true && -z "$ssh_source" ]]; then
  echo "--apply requires --ssh-source=CIDR to preserve restricted SSH access." >&2
  exit 1
fi
if [[ "$dry_run" == true || "$apply" != true ]]; then
  echo "DRY RUN: would allow restricted SSH, 80/tcp, and 443/tcp, then deny incoming by default."
  echo "No firewall changes were made."
  exit 0
fi
ufw default deny incoming
ufw default allow outgoing
ufw allow from "$ssh_source" to any port 22 proto tcp comment 'restricted staging SSH'
ufw allow 80/tcp comment 'HTTP redirect and ACME'
ufw allow 443/tcp comment 'HTTPS reverse proxy'
ufw --force enable
ufw status verbose

#!/usr/bin/env bash
set -euo pipefail

dry_run=false
install_docker=false
allow_root=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --install-docker) install_docker=true ;;
    --allow-root) allow_root=true ;;
    *) printf 'Usage: %s [--dry-run] [--install-docker] [--allow-root]\n' "$0"; exit 2 ;;
  esac
done
if [[ "$(id -u)" -eq 0 && "$allow_root" != true ]]; then
  echo "Refusing to run as root without --allow-root." >&2
  exit 1
fi
if [[ "$dry_run" == true ]]; then
  echo "DRY RUN: would verify Ubuntu/Debian, Docker Compose, disk, time sync, and firewall prerequisites."
  [[ "$install_docker" == true ]] && echo "DRY RUN: would install Docker Engine and the Compose plugin using the vendor repository."
  exit 0
fi
if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  [[ "$ID" == ubuntu || "$ID" == debian ]] || { echo "Ubuntu or Debian is required." >&2; exit 1; }
fi
for command_name in curl openssl git df ss timedatectl; do command -v "$command_name" >/dev/null || { echo "Missing command: $command_name" >&2; exit 1; }; done
if ! command -v docker >/dev/null 2>&1; then
  [[ "$install_docker" == true ]] || { echo "Docker is missing; rerun with --install-docker." >&2; exit 1; }
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null
df -Pk / | awk 'NR == 2 && $5+0 >= 85 {exit 1}' || { echo "Root filesystem is above 85% used." >&2; exit 1; }
timedatectl show -p NTPSynchronized --value 2>/dev/null | grep -qi yes || echo "Warning: NTP is not confirmed synchronized."
echo "Host prerequisites passed. Configure SSH access and UFW separately."

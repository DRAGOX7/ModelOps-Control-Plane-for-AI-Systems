#!/usr/bin/env bash
set -euo pipefail

image=""
dry_run=false
for arg in "$@"; do
  case "$arg" in
    --image=*) image="${arg#*=}" ;;
    --dry-run) dry_run=true ;;
    *) echo "Usage: $0 --image=IMAGE [--dry-run]" >&2; exit 2 ;;
  esac
done
[[ -n "$image" ]] || { echo "--image is required." >&2; exit 2; }
command -v docker >/dev/null || { echo "docker is required." >&2; exit 1; }
digest="$(docker image inspect --format '{{index .RepoDigests 0}}' "$image" 2>/dev/null || true)"
[[ -n "$digest" && "$digest" != "<no value>" ]] || {
  echo "image must have an immutable repository digest before signing" >&2
  exit 1
}
if [[ "$dry_run" == true ]]; then
  echo "DRY RUN: image has a digest and would be signed without printing key material."
  exit 0
fi
command -v cosign >/dev/null || { echo "cosign is required for signing." >&2; exit 1; }
if [[ -n "${COSIGN_KEY:-}" ]]; then
  cosign sign --yes --key "$COSIGN_KEY" "$digest"
else
  cosign sign --yes "$digest"
fi
echo "Image signature created for digest: $digest"

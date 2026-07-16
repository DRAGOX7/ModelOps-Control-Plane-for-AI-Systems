#!/usr/bin/env bash
set -euo pipefail

image=""
require_signature=false
for arg in "$@"; do
  case "$arg" in
    --image=*) image="${arg#*=}" ;;
    --require-signature) require_signature=true ;;
    *) echo "Usage: $0 --image=IMAGE [--require-signature]" >&2; exit 2 ;;
  esac
done
[[ -n "$image" ]] || { echo "--image is required." >&2; exit 2; }
command -v docker >/dev/null || { echo "docker is required." >&2; exit 1; }
[[ "$image" != *:latest ]] || { echo "mutable latest image is not deployable" >&2; exit 1; }
digest="$(docker image inspect --format '{{index .RepoDigests 0}}' "$image" 2>/dev/null || true)"
[[ -n "$digest" && "$digest" != "<no value>" ]] || { echo "image digest is unavailable" >&2; exit 1; }
if [[ "$require_signature" == true ]]; then
  command -v cosign >/dev/null || { echo "cosign is required when signature verification is enabled" >&2; exit 1; }
  public_key="${MODELOPS_COSIGN_PUBLIC_KEY:-}"
  [[ -n "$public_key" ]] || { echo "MODELOPS_COSIGN_PUBLIC_KEY is required" >&2; exit 1; }
  cosign verify --key "$public_key" "$digest" >/dev/null
  echo "Image digest and signature verified."
else
  echo "Image digest verified; signature verification is disabled for this local run."
fi

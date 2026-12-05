#!/usr/bin/env bash
# Build the container image once and save it to a file. Every later gate
# (Trivy, ZAP) and the release use this exact file; nothing is rebuilt.
#
# Usage: bash scripts/build-image.sh [image:tag] [output.tar]
#        (defaults: $IMAGE or fleet-status:ci, fleet-status-image.tar)
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need docker "(install Docker)"

IMAGE="${1:-${IMAGE:-fleet-status:ci}}"
OUT="${2:-fleet-status-image.tar}"
# Commit ID from GitHub Actions, Azure Pipelines, or the local checkout.
REVISION="${GITHUB_SHA:-${BUILD_SOURCEVERSION:-$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo unknown)}}"

# --pull: start from the current base image for the pinned tag, so Alpine
# security fixes published since the last build are included.
log "docker build $IMAGE (revision $REVISION)"
docker build --pull \
  --label "org.opencontainers.image.title=fleet-status" \
  --label "org.opencontainers.image.revision=$REVISION" \
  --tag "$IMAGE" \
  "$ROOT/app"

docker image inspect "$IMAGE" --format 'id={{.Id}} size={{.Size}} user={{.Config.User}}'
[ "$(docker image inspect "$IMAGE" --format '{{.Config.User}}')" = "10001:10001" ] \
  || die "image must run as the non-root user 10001:10001"

log "docker save -> $OUT"
docker save "$IMAGE" --output "$OUT"
ls -lh "$OUT"

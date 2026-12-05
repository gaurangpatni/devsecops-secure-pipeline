#!/usr/bin/env bash
# Gate: vulnerability scan with Trivy, plus the CycloneDX SBOM of the image.
#
# Usage: bash scripts/gate-trivy.sh fs    [dir]        (default: repository root)
#        bash scripts/gate-trivy.sh image <image.tar>  (output of `docker save`)
#
# Policy (security/trivy.yaml): fail on CRITICAL or HIGH with a fix available.
# Each run writes a full JSON report with every severity (for the record) and
# then runs the gate with the policy (for the decision).
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need trivy trivy

MODE="${1:?usage: gate-trivy.sh fs [dir] | image <image.tar>}"
CONFIG="$ROOT/security/trivy.yaml"
cd "$ROOT" # trivy.yaml uses repository-relative paths

# The vulnerability database is downloaded once per job. Retry, because the
# public registries that host it can rate-limit shared CI runners.
download_db() {
  local i
  for i in 1 2 3 4; do
    if trivy image --config "$CONFIG" --download-db-only --no-progress; then return 0; fi
    log "Trivy DB download failed (attempt $i); retrying in $((i * 15))s"
    sleep $((i * 15))
  done
  die "could not download the Trivy vulnerability database"
}

case "$MODE" in
  fs)
    TARGET="${2:-$ROOT}"
    NAME="Trivy filesystem"
    SCAN=(trivy fs --config "$CONFIG" --no-progress)
    ;;
  image)
    TAR="${2:?image tarball required}"
    TARGET="$TAR"
    NAME="Trivy image"
    SCAN=(trivy image --config "$CONFIG" --no-progress --input)
    ;;
  *) die "unknown mode: $MODE" ;;
esac

download_db
SLUG="trivy-$MODE"

log "$NAME: full report (all severities, informational)"
"${SCAN[@]}" "$TARGET" --skip-db-update --exit-code 0 \
  --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL --ignore-unfixed=false \
  --format json --output "$REPORT_DIR/$SLUG.json"

if [ "$MODE" = image ]; then
  log "$NAME: CycloneDX SBOM"
  "${SCAN[@]}" "$TARGET" --skip-db-update --exit-code 0 \
    --format cyclonedx --output "$REPORT_DIR/sbom.cdx.json"
fi

log "$NAME: gate (CRITICAL/HIGH with a fix available)"
set +e
"${SCAN[@]}" "$TARGET" --skip-db-update --format table 2>&1 | tee "$REPORT_DIR/$SLUG.log"
rc=${PIPESTATUS[0]}
set -e

case "$rc" in
  0) result "$NAME (Trivy)" PASS "no fixable CRITICAL/HIGH vulnerabilities" ;;
  1) result "$NAME (Trivy)" FAIL "fixable CRITICAL/HIGH vulnerabilities; see $SLUG.log" ;;
  *) result "$NAME (Trivy)" ERROR "trivy exited with $rc" ;;
esac
exit "$rc"

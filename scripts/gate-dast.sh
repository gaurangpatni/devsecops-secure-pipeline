#!/usr/bin/env bash
# Gate: OWASP ZAP baseline scan (passive DAST) against the running app.
#
# Usage: bash scripts/gate-dast.sh image <image:tag>   start the container, scan it, stop it
#        bash scripts/gate-dast.sh url   <http://...>   scan something already running
#
# Fails (exit 1) only on alerts marked FAIL in security/zap-rules.tsv. WARN
# alerts are listed in the log and HTML report but never fail the job (-I).
# Exit 3 means ZAP itself failed to run; that is reported as an error, not a pass.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need docker "(install Docker)"

# Pinned to the ZAP release. Published to both registries by the ZAP project.
ZAP_IMAGE="${ZAP_IMAGE:-ghcr.io/zaproxy/zaproxy:2.17.1}"
ZAP_IMAGE_FALLBACK="${ZAP_IMAGE_FALLBACK:-docker.io/zaproxy/zap-stable:2.17.1}"
APP_PORT="${APP_PORT:-8080}"
CONTAINER="fleet-status-dast"

MODE="${1:?usage: gate-dast.sh image <image:tag> | url <http://...>}"
ARG="${2:?second argument required}"

# shellcheck disable=SC2329 # called by the EXIT trap
cleanup() {
  if [ "$MODE" = image ]; then
    docker logs "$CONTAINER" > "$REPORT_DIR/app-container.log" 2>&1 || true
    docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

if [ "$MODE" = image ]; then
  log "Starting $ARG with a read-only root filesystem, no capabilities, non-root user"
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  docker run --detach --name "$CONTAINER" \
    --publish "127.0.0.1:${APP_PORT}:8080" \
    --read-only --tmpfs /tmp \
    --cap-drop ALL --security-opt no-new-privileges:true \
    --memory 256m --pids-limit 128 \
    "$ARG" >/dev/null

  # Wait for the image's own HEALTHCHECK to report healthy (max 60 s).
  status=starting
  for _ in $(seq 1 30); do
    status="$(docker inspect --format '{{.State.Health.Status}}' "$CONTAINER" 2>/dev/null || echo missing)"
    case "$status" in healthy | unhealthy | missing) break ;; esac
    sleep 2
  done
  if [ "$status" != healthy ]; then
    docker logs "$CONTAINER" || true
    result "DAST (OWASP ZAP baseline)" ERROR "container did not become healthy (status: $status)"
    exit 3
  fi
  TARGET="http://127.0.0.1:${APP_PORT}"
  curl -fsS "$TARGET/healthz" && echo
else
  TARGET="$ARG"
fi

# ZAP runs as uid 1000 inside its container and writes reports to /zap/wrk.
WRK="$REPORT_DIR/zap"
mkdir -p "$WRK"
chmod 0777 "$WRK"
cp "$ROOT/security/zap-rules.tsv" "$WRK/zap-rules.tsv"

log "Pulling $ZAP_IMAGE"
pulled=""
for img in "$ZAP_IMAGE" "$ZAP_IMAGE_FALLBACK"; do
  for i in 1 2 3; do
    if docker pull --quiet "$img"; then pulled="$img"; break 2; fi
    sleep $((i * 10))
  done
done
[ -n "$pulled" ] || { result "DAST (OWASP ZAP baseline)" ERROR "could not pull the ZAP image"; exit 3; }

log "ZAP baseline: $TARGET (rules: security/zap-rules.tsv)"
set +e
# --network host lets ZAP reach the app on 127.0.0.1. -m 1: spider for at most
# one minute. -I: warnings never fail the job. -c: our FAIL/WARN/IGNORE rules.
docker run --rm --network host \
  --volume "$WRK:/zap/wrk:rw" \
  "$pulled" zap-baseline.py \
  -t "$TARGET" \
  -c zap-rules.tsv \
  -m 1 -I \
  -r zap-report.html -J zap-report.json -w zap-report.md 2>&1 | tee "$REPORT_DIR/zap.log"
rc=${PIPESTATUS[0]}
set -e

case "$rc" in
  0) result "DAST (OWASP ZAP baseline)" PASS "no FAIL-level alerts; warnings, if any, are in zap-report.html" ;;
  1) result "DAST (OWASP ZAP baseline)" FAIL "FAIL-level alerts; see zap-report.html" ;;
  *) result "DAST (OWASP ZAP baseline)" ERROR "zap-baseline.py exited with $rc"; rc=3 ;;
esac
exit "$rc"

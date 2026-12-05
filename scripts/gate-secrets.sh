#!/usr/bin/env bash
# Gate: secret scan with Gitleaks over the full git history.
#
# Usage: bash scripts/gate-secrets.sh [repo-dir]   (default: repository root)
# Fails (exit 1) on any finding. Secrets are redacted in the log and report.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need gitleaks gitleaks

TARGET="${1:-$ROOT}"
log "Gitleaks: every commit in $TARGET"
set +e
gitleaks git "$TARGET" \
  --config "$ROOT/security/gitleaks.toml" \
  --redact \
  --no-banner \
  --verbose \
  --exit-code 1 \
  --report-format json \
  --report-path "$REPORT_DIR/gitleaks.json" 2>&1 | tee "$REPORT_DIR/gitleaks.log"
rc=${PIPESTATUS[0]}
set -e

case "$rc" in
  0) result "Secret scan (Gitleaks)" PASS "no secrets in any commit" ;;
  1) result "Secret scan (Gitleaks)" FAIL "secrets found; see gitleaks.json (values redacted)" ;;
  *) result "Secret scan (Gitleaks)" ERROR "gitleaks exited with $rc" ;;
esac
exit "$rc"

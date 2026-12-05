#!/usr/bin/env bash
# Gate: infrastructure as code, Dockerfile and pipeline definitions.
#
# Usage: bash scripts/gate-iac.sh [dir]   (default: repository root)
# 1. terraform fmt -check and validate for infra/terraform (when present).
#    Set REQUIRE_TERRAFORM=1 in CI so a missing terraform binary is an error.
# 2. Checkov with security/checkov.yaml. Any failed check fails the gate.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need checkov python

TARGET="${1:-$ROOT}"
TF_DIR="$TARGET/infra/terraform"

if [ -d "$TF_DIR" ]; then
  if command -v terraform >/dev/null 2>&1; then
    log "terraform fmt -check and validate: $TF_DIR"
    terraform -chdir="$TF_DIR" fmt -check -recursive -diff
    terraform -chdir="$TF_DIR" init -backend=false -input=false -no-color >/dev/null
    terraform -chdir="$TF_DIR" validate -no-color
  elif [ "${REQUIRE_TERRAFORM:-0}" = "1" ]; then
    die "terraform not found. Run: bash scripts/install-tools.sh terraform"
  else
    log "terraform not installed: skipping fmt/validate (Checkov still runs)"
  fi
fi

log "Checkov: $TARGET"
set +e
checkov --directory "$TARGET" \
  --config-file "$ROOT/security/checkov.yaml" \
  --output cli --output junitxml \
  --output-file-path "console,$REPORT_DIR/checkov-junit.xml" 2>&1 | tee "$REPORT_DIR/checkov.log"
rc=${PIPESTATUS[0]}
set -e

case "$rc" in
  0) result "IaC scan (Checkov)" PASS "Terraform, Dockerfile and pipeline YAML pass; skips are inline with reasons" ;;
  1) result "IaC scan (Checkov)" FAIL "failed checks; see checkov.log" ;;
  *) result "IaC scan (Checkov)" ERROR "checkov exited with $rc" ;;
esac
exit "$rc"

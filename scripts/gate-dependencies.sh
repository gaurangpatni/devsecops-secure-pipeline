#!/usr/bin/env bash
# Gate: known vulnerabilities in Python dependencies, with pip-audit.
#
# Usage: bash scripts/gate-dependencies.sh [requirements-file ...]
#        (default: app/requirements.txt app/requirements-dev.txt)
# Fails (exit 1) on any known vulnerability in a pinned package. Files are fully
# pinned lock files, so --no-deps audits exactly what is listed and nothing is
# installed. --strict also fails if a package cannot be audited.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"
need pip-audit python

files=("$@")
[ ${#files[@]} -gt 0 ] || files=("$ROOT/app/requirements.txt" "$ROOT/app/requirements-dev.txt")
args=()
for f in "${files[@]}"; do args+=(--requirement "$f"); done

log "pip-audit: ${files[*]}"
set +e
pip-audit "${args[@]}" \
  --no-deps --disable-pip --strict \
  --progress-spinner off \
  --vulnerability-service pypi \
  --desc on 2>&1 | tee "$REPORT_DIR/pip-audit.log"
rc=${PIPESTATUS[0]}
set -e

case "$rc" in
  0) result "Dependency check (pip-audit)" PASS "no known vulnerabilities in pinned packages" ;;
  1) result "Dependency check (pip-audit)" FAIL "vulnerable packages; upgrade to the fix version shown" ;;
  *) result "Dependency check (pip-audit)" ERROR "pip-audit exited with $rc" ;;
esac
exit "$rc"

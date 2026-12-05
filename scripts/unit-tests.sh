#!/usr/bin/env bash
# Unit tests for the app. Installs the hash-locked dependencies into the
# active Python (use a virtual environment locally) and runs pytest.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"

PY="${PYTHON:-python3}"
log "Installing app and test dependencies (--require-hashes)"
"$PY" -m pip install --disable-pip-version-check --quiet --require-hashes \
  -r "$ROOT/app/requirements.txt" -r "$ROOT/app/requirements-dev.txt"

log "pytest"
cd "$ROOT/app"
"$PY" -m pytest --junitxml="$REPORT_DIR/pytest.xml"

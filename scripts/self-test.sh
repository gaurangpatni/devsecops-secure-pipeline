#!/usr/bin/env bash
# Gate self-test: prove each gate BLOCKS bad changes.
#
# Copies the fixtures in examples/insecure/ to a temporary folder (outside the
# path the main scans exclude) and runs the SAME gate scripts with the SAME
# config files against them. The self-test passes only if every gate fails,
# and fails for the expected reason (a known rule or advisory ID in its log).
#
# Usage: bash scripts/self-test.sh [secrets] [dependencies] [iac] [trivy] [dast]
#        (default: all five; dast needs Docker)
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"

FIXTURES="$ROOT/examples/insecure"
WORK="$(mktemp -d)"
SERVER_PID=""
# shellcheck disable=SC2329 # called by the EXIT trap
cleanup() {
  [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true
  rm -rf "$WORK"
}
trap cleanup EXIT

# Reports of the self-test go to their own folder so they never mix with the
# reports of the real scans.
export REPORT_DIR="$REPORT_DIR/self-test"
mkdir -p "$REPORT_DIR"
SCRIPTS="$ROOT/scripts"
failures=0
rows=()

# expect_block <name> <log file> <regex the log must contain> -- <command...>
expect_block() {
  local name="$1" logfile="$2" pattern="$3"
  shift 4
  log "Self-test: $name must block"
  set +e
  # Expected failures must not land in the CI job summary as gate results.
  GITHUB_STEP_SUMMARY="" "$@"
  local rc=$?
  set -e
  local verdict detail
  if [ "$rc" -eq 0 ]; then
    verdict=FAIL; detail="gate did NOT block the insecure fixture"
  elif [ "$rc" -ne 1 ]; then
    verdict=FAIL; detail="gate errored (exit $rc) instead of blocking"
  elif ! grep -Eq "$pattern" "$REPORT_DIR/$logfile"; then
    verdict=FAIL; detail="gate blocked, but '$pattern' not found in $logfile"
  else
    verdict=PASS; detail="blocked as expected (exit 1, matched '$pattern')"
  fi
  [ "$verdict" = PASS ] || failures=$((failures + 1))
  rows+=("| $name | $verdict | $detail |")
  printf '[%s] %s: %s\n' "$verdict" "$name" "$detail"
}

run_secrets() {
  # A throwaway git repository with the fake secret committed, as a developer would.
  local repo="$WORK/secrets-repo"
  mkdir -p "$repo/config"
  cp "$FIXTURES/secrets/app-settings.env" "$repo/config/app-settings.env"
  git -C "$repo" init --quiet --initial-branch main
  git -C "$repo" add .
  git -C "$repo" -c user.name=self-test -c user.email=self-test@example.invalid \
    commit --quiet --message "add settings"
  expect_block "Secret scan (Gitleaks)" gitleaks.log 'generic-api-key' -- \
    bash "$SCRIPTS/gate-secrets.sh" "$repo"
}

run_dependencies() {
  mkdir -p "$WORK/python"
  cp "$FIXTURES/python/requirements.txt.fixture" "$WORK/python/requirements.txt"
  expect_block "Dependency check (pip-audit)" pip-audit.log '(PYSEC|GHSA)-' -- \
    bash "$SCRIPTS/gate-dependencies.sh" "$WORK/python/requirements.txt"
}

run_iac() {
  mkdir -p "$WORK/iac"
  cp -R "$FIXTURES/terraform" "$FIXTURES/docker" "$WORK/iac/"
  expect_block "IaC scan (Checkov)" checkov.log 'CKV_AZURE_14' -- \
    bash "$SCRIPTS/gate-iac.sh" "$WORK/iac"
  grep -q 'CKV_DOCKER_3' "$REPORT_DIR/checkov.log" \
    || { failures=$((failures + 1)); rows+=("| IaC scan (Checkov), Dockerfile | FAIL | CKV_DOCKER_3 (root user) not reported |"); }
}

run_trivy() {
  mkdir -p "$WORK/trivy"
  cp "$FIXTURES/python/requirements.txt.fixture" "$WORK/trivy/requirements.txt"
  expect_block "Trivy filesystem (Trivy)" trivy-fs.log 'CVE-[0-9]{4}-' -- \
    bash "$SCRIPTS/gate-trivy.sh" fs "$WORK/trivy"
}

run_dast() {
  # python -m http.server sends no security headers and leaks its version.
  cp -R "$FIXTURES/web" "$WORK/web"
  python3 -m http.server 8081 --bind 127.0.0.1 --directory "$WORK/web" >"$REPORT_DIR/http-server.log" 2>&1 &
  SERVER_PID=$!
  sleep 2
  expect_block "DAST (OWASP ZAP baseline)" zap.log 'FAIL-NEW: .*\[10021\]' -- \
    bash "$SCRIPTS/gate-dast.sh" url "http://127.0.0.1:8081"
}

gates=("$@")
[ ${#gates[@]} -gt 0 ] || gates=(secrets dependencies iac trivy dast)
for g in "${gates[@]}"; do
  case "$g" in
    secrets | dependencies | iac | trivy | dast) "run_$g" ;;
    *) die "unknown gate: $g" ;;
  esac
done

{
  printf '\n### Gate self-test\n\nEach gate was run against examples/insecure/ and must block it.\n\n'
  printf '| Gate | Self-test | Detail |\n|---|---|---|\n'
  printf '%s\n' "${rows[@]}"
} | tee "$REPORT_DIR/self-test.md"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then cat "$REPORT_DIR/self-test.md" >> "$GITHUB_STEP_SUMMARY"; fi

if [ "$failures" -gt 0 ]; then
  echo "Self-test FAILED: $failures gate(s) did not block as expected." >&2
  exit 1
fi
echo "Self-test passed: every gate blocked its insecure fixture."

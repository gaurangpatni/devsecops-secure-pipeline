# Shared helpers for the gate scripts. Sourced, not executed.
# shellcheck shell=bash

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPORT_DIR="${REPORT_DIR:-reports}"
case "$REPORT_DIR" in /*) ;; *) REPORT_DIR="$ROOT/$REPORT_DIR" ;; esac
TOOLS_BIN="${TOOLS_BIN:-$ROOT/.tools/bin}"
export ROOT REPORT_DIR TOOLS_BIN
export PATH="$TOOLS_BIN:$PATH"
mkdir -p "$REPORT_DIR"

log() { printf '\n==> %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 2; }

need() {
  command -v "$1" >/dev/null 2>&1 || die "$1 not found. Run: bash scripts/install-tools.sh $2"
}

# Gate result line, also added to the CI job summary when there is one
# (GitHub Actions sets GITHUB_STEP_SUMMARY; on Azure Pipelines it is unset).
result() {
  local gate="$1" status="$2" detail="$3"
  printf '\n[%s] %s: %s\n' "$status" "$gate" "$detail"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    printf -- '- **%s** %s: %s\n' "$status" "$gate" "$detail" >> "$GITHUB_STEP_SUMMARY"
  fi
}

#!/usr/bin/env bash
# Install the pinned scanner tools. Every binary download is checked against a
# SHA-256 written in this file, so a replaced release asset fails the install.
#
# Usage: bash scripts/install-tools.sh [gitleaks] [trivy] [terraform] [python]
#   gitleaks, trivy, terraform  -> $TOOLS_BIN (default .tools/bin), Linux x86_64
#   python                      -> Checkov and pip-audit into the active Python,
#                                  from security/ci-tools.txt (hash-locked)
# With no arguments, installs everything.
set -euo pipefail
# shellcheck source=scripts/lib.sh
source "$(dirname "$0")/lib.sh"

GITLEAKS_VERSION="8.30.1"
GITLEAKS_SHA256="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
TRIVY_VERSION="0.77.0"
TRIVY_SHA256="c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6"
TERRAFORM_VERSION="1.17.3"
TERRAFORM_SHA256="c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510"

[ "$(uname -s)-$(uname -m)" = "Linux-x86_64" ] \
  || die "binary tools are pinned for Linux x86_64 only (found $(uname -s)-$(uname -m)). Use WSL, a Linux VM or GitHub Codespaces."

mkdir -p "$TOOLS_BIN"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fetch() { # url sha256 dest
  curl -fsSL --retry 4 --retry-delay 5 --retry-all-errors -o "$3" "$1"
  echo "$2  $3" | sha256sum --check --strict --quiet \
    || die "checksum mismatch for $1"
}

install_gitleaks() {
  log "Gitleaks $GITLEAKS_VERSION"
  fetch "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" \
    "$GITLEAKS_SHA256" "$TMP/gitleaks.tar.gz"
  tar -xzf "$TMP/gitleaks.tar.gz" -C "$TMP" gitleaks
  install -m 0755 "$TMP/gitleaks" "$TOOLS_BIN/gitleaks"
  gitleaks version
}

install_trivy() {
  log "Trivy $TRIVY_VERSION"
  fetch "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" \
    "$TRIVY_SHA256" "$TMP/trivy.tar.gz"
  tar -xzf "$TMP/trivy.tar.gz" -C "$TMP" trivy
  install -m 0755 "$TMP/trivy" "$TOOLS_BIN/trivy"
  trivy --version | head -n 1
}

install_terraform() {
  log "Terraform $TERRAFORM_VERSION"
  fetch "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_amd64.zip" \
    "$TERRAFORM_SHA256" "$TMP/terraform.zip"
  python3 -m zipfile -e "$TMP/terraform.zip" "$TMP/terraform-bin"
  install -m 0755 "$TMP/terraform-bin/terraform" "$TOOLS_BIN/terraform"
  terraform version | head -n 1
}

install_python_tools() {
  log "Checkov and pip-audit (security/ci-tools.txt)"
  local py="${PYTHON:-python3}"
  "$py" -m pip install --disable-pip-version-check --quiet --require-hashes --no-deps -r "$ROOT/security/ci-tools.txt"
  checkov --version
  pip-audit --version
}

tools=("$@")
[ ${#tools[@]} -gt 0 ] || tools=(gitleaks trivy terraform python)
for t in "${tools[@]}"; do
  case "$t" in
    gitleaks) install_gitleaks ;;
    trivy) install_trivy ;;
    terraform) install_terraform ;;
    python) install_python_tools ;;
    *) die "unknown tool: $t" ;;
  esac
done

# Make the tools visible to later CI steps.
if [ -n "${GITHUB_PATH:-}" ]; then echo "$TOOLS_BIN" >> "$GITHUB_PATH"; fi
if [ -n "${TF_BUILD:-}" ]; then echo "##vso[task.prependpath]$TOOLS_BIN"; fi

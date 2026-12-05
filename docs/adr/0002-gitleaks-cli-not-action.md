# 0002. Gitleaks CLI from GitHub releases, checksum-pinned, not the Gitleaks action

- Status: accepted
- Date: 2026-12-04

## Context

Gitleaks can run as the `gitleaks/gitleaks-action` GitHub Action or as the open source CLI. The action requires a license key for repositories owned by organizations and only works on GitHub Actions. This repository must also run on Azure Pipelines and on a laptop, and must need no secrets.

Tool downloads are a supply-chain risk of their own: a release asset or a mutable tag can be replaced after a version was reviewed.

## Decision

`scripts/install-tools.sh` downloads the Gitleaks CLI (and Trivy and Terraform) from the project's release URL for a pinned version and checks it against a SHA-256 written in the script. A mismatch stops the job. Python tools (Checkov, pip-audit) are installed from `security/ci-tools.txt` with `pip --require-hashes`.

Gitleaks runs as `gitleaks git` over the full history (`fetch-depth: 0`), with `--redact` so secret values never appear in logs or reports.

## Why

- Same binary, same flags on GitHub Actions, Azure Pipelines and locally; no license key, no token.
- The pinned checksum makes the download fail closed if the asset changes.
- Scanning history catches a secret that was committed and later deleted: it is still in the repository and still leaked.

## Consequences

- Upgrading a tool means changing two values (version and SHA-256) in one file.
- The checksums are for Linux x86_64 only.
- Full-history scans get slower as the repository grows; `--log-opts` can limit them to the PR's commits later.

# 0003. Gate thresholds: block what the team can fix

- Status: accepted
- Date: 2026-12-04

## Context

A gate that fails for reasons the team cannot act on gets switched off. Vulnerability databases change every day: a scan that was green yesterday can go red today because a new CVE was published for a base-image package that has no fix yet. Heuristic DAST rules raise false positives. At the same time, a gate that never fails proves nothing.

## Decision

| Gate | Blocks on | Reported, not blocking | Config |
|---|---|---|---|
| Gitleaks | any finding | – | `security/gitleaks.toml` |
| pip-audit | any known vulnerability in a pinned package; `--strict` also fails on a package it cannot audit | – | `scripts/gate-dependencies.sh` |
| Checkov | any failed check | checks skipped inline with `#checkov:skip=ID:reason` | `security/checkov.yaml` |
| Trivy (fs and image) | CRITICAL or HIGH **with a fixed version** (`ignore-unfixed`) | all other severities and unfixed findings, in `trivy-*.json` | `security/trivy.yaml`, `security/trivy-ignore.yaml` |
| ZAP baseline | rules marked `FAIL` in `security/zap-rules.tsv` (headers, cookies, information leaks) | `WARN` rules (`-I`), e.g. suspicious comments, timestamps | `security/zap-rules.tsv` |

Accepted exceptions go in the file of the tool, next to a reason: inline Checkov skips, `security/trivy-ignore.yaml` entries with an `expired_at` date, `IGNORE` lines in the ZAP rules.

Base image: `python:3.13.18-alpine3.24`, pinned to the Python patch and Alpine minor release, built with `--pull` and `apk upgrade --no-cache`. pip is removed from the runtime image.

## Why

- `ignore-unfixed` keeps the image gate about actions the team can take (upgrade). Unfixed findings stay visible in the JSON report and the SBOM.
- Python dependencies are fully pinned and hash-locked, so any advisory against them has an upgrade path; blocking on all of them is fair.
- ZAP's header and leak rules are deterministic for a JSON API; heuristic rules are not, so they warn.
- Pinning the base tag (not the digest) plus `apk upgrade` means every build includes Alpine security fixes published since the image was built. With `ignore-unfixed`, an OS finding can only block if Alpine has shipped a fix, and the build already installs it. A digest pin would freeze known-fixed vulnerabilities into the image until someone bumps it.

## Consequences

- A new HIGH/CRITICAL advisory with a fix in Flask, Gunicorn or their dependencies turns CI red until the lock file is updated. That is the intended behaviour.
- Builds are not bit-for-bit reproducible because `apk upgrade` pulls current packages. The released artifact is the saved image file, not a rebuild, so what was scanned is what is released.
- Digest pinning with automated update PRs (Renovate or Dependabot) is the next step (README, Limitations).

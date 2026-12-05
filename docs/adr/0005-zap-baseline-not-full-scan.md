# 0005. OWASP ZAP baseline scan in every PR, not a full active scan

- Status: accepted
- Date: 2026-12-04

## Context

Static scanners cannot see what the running app sends: response headers, error pages, cookies. OWASP ZAP offers a baseline scan (spider plus passive rules, no attacks) and a full scan (adds active attacks such as injection payloads). A full scan of even a small app can take tens of minutes and its results vary between runs.

## Decision

The `dast` job runs `zap-baseline.py` from the pinned `ghcr.io/zaproxy/zaproxy:2.17.1` image (fallback: the same tag on Docker Hub) against the built image, started with a read-only root filesystem, all capabilities dropped and its non-root user. The spider runs for at most one minute. `-I` makes warnings non-fatal; `-c security/zap-rules.tsv` marks the rules that fail the gate.

## Why

- Passive checks finish in about a minute and give the same result every run, so the gate is fit for every pull request.
- It tests the real image with the real runtime settings, which catches header or error-page regressions that unit tests miss.
- No attack traffic, so it is safe to run against anything.

## Consequences

- No active testing: injection, authentication and business-logic flaws are not covered. A scheduled full scan or an API scan against the OpenAPI definition is a next step.
- The packaged scan updates ZAP add-ons when it starts, so rule behaviour can change slightly between ZAP image rebuilds; only rules listed as `FAIL` can block.

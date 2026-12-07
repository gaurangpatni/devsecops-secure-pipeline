# 0003: Six gates, and when each one blocks

**Status:** Accepted

## Context

A gate that blocks too often gets switched off; a gate that never blocks is decoration. Each gate needs a clear rule for "stop" that a developer can fix.

## Decision

| Gate | Tool | Blocks when | Why this rule |
|---|---|---|---|
| 1. Secrets | Gitleaks 8.30.1 | Any finding, in any commit | A secret deleted later is still in the history. Values are redacted in logs. One allowlisted path: v1's removed fake-key fixture |
| 2. Risky code | Bandit 1.9.4 | Any finding in app code (tests excluded) | The app is small; every finding is cheap to fix or to justify with `# nosec` and a reason |
| 3. Vulnerable libraries | pip-audit 2.10.1 | Any known vulnerability in `requirements.txt` | Uses the Python Packaging Advisory Database, the source closest to PyPI |
| 4. Vulnerable libraries, second check | Trivy 0.77.0 | HIGH or CRITICAL with a fixed version (`--ignore-unfixed`) | A second database catches what the first misses; blocking only on fixable problems means the developer always has an action |
| 5. Infrastructure | `terraform fmt`/`validate`, Checkov 3.4.14 | Any failed check | Accepted exceptions are inline `#checkov:skip=ID:reason` next to the resource, so they are reviewed with the code |
| 6. Live app | OWASP ZAP 2.17.1 (passive scan) | Any Medium or High alert | Missing security headers and similar issues are Medium; Low and informational alerts are reported, not blocking |

Plus a CycloneDX **SBOM** from Trivy on every run. It is not a gate: it is the list that answers "are we affected?" when a new vulnerability is announced.

Gates 1-5 run with `succeededOrFailed()` (`success() || failure()` on GitHub), so one run shows every problem at once. Any failure still fails the stage.

## Consequences

- Every gate has been shown to block a deliberately bad change (runbook Part J).
- Two vulnerability scanners overlap on purpose. pip-audit blocks on any severity; Trivy is the stricter-source, narrower rule.
- Passive ZAP sends no attacks, so it is safe to run on every deploy, but it does not find injection or logic flaws.

## Alternatives considered

- **ZAP active scan:** finds more, but sends attack traffic and takes much longer; better as a scheduled job outside the deploy path.
- **Blocking on every Trivy severity:** would fail on issues with no fix available, which a developer can't act on.

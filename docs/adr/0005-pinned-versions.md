# 0005: Pin every tool and provider version

**Status:** Accepted

## Context

A gate that passes today and fails tomorrow with no code change, because a scanner or provider updated itself, teaches people to ignore red builds.

## Decision

- Terraform 1.17.3 and the `hashicorp/azurerm` provider `~> 4.81` (4.81 or a later 4.x, never 5.x). The lock file the Plan stage creates is reused by Apply.
- Gitleaks, Trivy, ZAP and Terraform downloads are checked against published SHA-256 checksums before use.
- Bandit, pip-audit, Checkov and pytest run at pinned versions (`pipx run --spec tool==version`), each in its own environment, because Checkov and pytest need different versions of the same library.
- App libraries are pinned in `app/requirements.txt`, including their dependencies.
- GitHub actions are pinned to major versions; the workflow token can only read the repository.

## Consequences

- Results are repeatable between the self-hosted agent, GitHub's runners and a laptop.
- Updates are deliberate: change the version in `azure-pipelines.yml`, `.github/workflows/ci.yml` and runbook Part E, and let the gates check the result.
- The vulnerability databases themselves are not pinned (they must be current to be useful), so pip-audit and Trivy can start failing when a new vulnerability is published. That is the intended behaviour.

## Alternatives considered

- **Latest of everything:** less upkeep, unpredictable failures.
- **azurerm 5.x:** newer, but 4.81 is the version this code was validated and scanned with. Moving to 5.x is a planned upgrade, not a side effect.

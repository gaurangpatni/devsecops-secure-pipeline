## What changes

<!-- One or two sentences. App code, infra, scanner config, or pipeline? -->

## Why

<!-- Ticket, incident or request this answers. -->

## Checklist

- [ ] All checks green, including **Quality gate** (it is the required check)
- [ ] Dependencies changed? `requirements*.txt` regenerated with hashes from the `.in` files
- [ ] Any new `#checkov:skip`, Trivy exception or ZAP rule change has a written reason (and an expiry date for Trivy)
- [ ] No real secrets, keys or customer data anywhere in the diff, including test files
- [ ] Docs updated (README, runbook, ADR if a design decision changed)

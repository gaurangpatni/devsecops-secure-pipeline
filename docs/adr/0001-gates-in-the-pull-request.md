# 0001. Security gates run in the pull request, as shared scripts

- Status: accepted
- Date: 2026-12-04

## Context

The scenario's problem is timing: secrets, vulnerable libraries and weak infrastructure settings are found in an audit months after release. Scanning after merge (nightly, or in a release pipeline) still lets the change into `main`, where other work builds on it and the fix competes with new features.

The same gates also have to be available to teams on Azure DevOps.

## Decision

- Every gate runs on `pull_request` (and again on `push` to `main`). A `quality-gate` job `needs:` every gate and is the single check to mark as required in the branch ruleset. A failing gate keeps the merge button disabled.
- Each gate is a script in `scripts/` with its thresholds in `security/`. `.github/workflows/ci.yml` and the Azure Pipelines templates are thin wrappers that install pinned tools and call the scripts. A developer can run the same script locally.
- A `gate-self-test` job runs the same scripts against `examples/insecure/` and passes only if every gate blocks, for the expected rule ID.

## Why

- The engineer who made the change sees the finding minutes after pushing, with the diff still in mind.
- One script per gate means one place to change a version or threshold, and the GitHub and Azure DevOps pipelines cannot drift apart.
- A gate that silently stops working (renamed config, wrong path, tool update) turns CI red through the self-test instead of passing everything.

## Consequences

- Every pull request takes the time of the slowest gate (the ZAP and self-test jobs, a few minutes). Gates run in parallel to keep this down.
- Scripts are Bash and assume Linux x86_64 runners; Windows developers use WSL or Codespaces.
- Marking `Quality gate` as required is a repository setting, not code (RUNBOOK part B, step B1).

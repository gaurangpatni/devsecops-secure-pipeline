# DevSecOps Secure Pipeline

Security checks that run as release gates on every pull request: a change with a leaked secret, a vulnerable library or an insecure infrastructure setting is blocked before it can be released.

[![ci](https://github.com/gaurangpatni/devsecops-secure-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/gaurangpatni/devsecops-secure-pipeline/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-blue)

> Pipeline runs on every pull request in this repo; Azure DevOps templates included. Portfolio project with a sample app; not used in production.

## Business case

**Scenario:** a robotaxi company in Berlin runs fleet-operations software on Azure: services that report vehicle state to the remote-operations team. Several software teams ship changes every day. CI builds the code and runs unit tests; nothing else is checked before release. Partners and auditors ask for evidence of security testing and for a list of the components in each release.

**The problem.** Leaked secrets, vulnerable libraries and misconfigured infrastructure reach production and are found in an audit, not in review.

**Why it costs the business**

- **Late, expensive fixes.** A problem found months after release is fixed under deadline pressure, by someone who no longer has the change in mind.
- **Audit findings.** There is no record that a release was checked for secrets, known vulnerabilities or insecure settings, so findings and evidence requests pile up.
- **Exposure window.** A leaked password or a library with a public exploit is live from release until someone happens to notice.
- **No component inventory.** When a new CVE is announced, nobody can answer "are we affected?" without digging through images by hand.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/current-state-dark.svg">
  <img src="docs/images/current-state-light.svg" alt="Current state: an engineer pushes a change, CI only builds and runs unit tests, the image is released to Azure App Service, and weeks to months later an audit finds a password in git history, a library with a published CVE, a web app that accepts TLS 1.0 and FTP, API responses without security headers, and no list of components." width="100%">
</picture>

## Solution

Every pull request passes the same security gates, and a single quality gate decides whether the change may be merged and released.

- **Six gates, one script each.** Gitleaks (secrets in every commit), pip-audit (dependencies), Checkov (Terraform, Dockerfile, pipeline YAML), Trivy (repository and image), OWASP ZAP baseline (the running container) and a CycloneDX SBOM. Thresholds live in `security/`, one file per tool.
- **A quality gate that blocks.** The `quality-gate` job needs every gate. It is the required check for `main`; the release job only runs after it passes.
- **Proof that the gates block.** `gate-self-test` runs the same scripts and configs against deliberately insecure fixtures and passes only if every gate fails there, for the expected rule.
- **Build once, release what was scanned.** The image is built once and saved to a file; Trivy, ZAP and the release all use that file.
- **Same gates in Azure DevOps.** Reusable Azure Pipelines templates call the same scripts and add an approval before release.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/solution-dark.svg">
  <img src="docs/images/solution-light.svg" alt="Solution: engineer, pull request, six security gates (Gitleaks, pip-audit, Checkov, Trivy, ZAP baseline, SBOM), quality gate, release candidate. A change with a leaked password is blocked at Gitleaks. A self-test shows each gate blocking an insecure fixture." width="100%">
</picture>

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
  <img src="docs/images/architecture-light.svg" alt="Architecture: the repository holds the app, Terraform, scanner configs, gate scripts and pipeline definitions. A CI runner without cloud credentials runs source gates (Gitleaks, pip-audit, Checkov, Trivy fs), builds the image once, runs artifact gates (Trivy image with SBOM, ZAP baseline against the container) and the quality gate. The release candidate (image, SBOM, checksums) is the input for the Azure App Service target described in Terraform, which CI validates but does not deploy." width="100%">
</picture>

| Part | What it is | Code |
|---|---|---|
| App | `fleet-status`, a small Flask API (4 endpoints, no cookies, no database) that sets strict security headers on every response; 17 unit tests | [`app/`](app/) |
| Container | Python 3.13 on Alpine 3.24, multi-stage, hash-locked dependencies, pip removed, non-root UID 10001, health check; run read-only with all capabilities dropped | [`app/Dockerfile`](app/Dockerfile) |
| Gates | One Bash script per gate; same scripts in GitHub Actions, Azure Pipelines and locally | [`scripts/`](scripts/) |
| Policy | Scanner configs and thresholds, one file per tool | [`security/`](security/) |
| Fixtures | Insecure on purpose; the self-test must see every gate block them | [`examples/insecure/`](examples/insecure/) |
| Azure target | App Service (Linux container): HTTPS only, TLS 1.3, Entra ID sign-in, managed identity, logs to Log Analytics. Validated, not deployed | [`infra/terraform/`](infra/terraform/) |
| Pipelines | GitHub Actions workflow (runs here); Azure Pipelines templates (same gates, not run here) | [`ci.yml`](.github/workflows/ci.yml), [`pipelines/azure-devops/`](pipelines/azure-devops/) |

**Where the gates sit:** source gates run on the commit before anything is built; artifact gates run on the built image and the running container; the quality gate sits between all of them and the release.

## Tech stack

| Area | Tools |
|---|---|
| App | Python 3.13, Flask 3.1, Gunicorn 27, pytest 9; dependencies locked with hashes (`uv pip compile --generate-hashes`) |
| Container | Docker, `python:3.13.18-alpine3.24` |
| Secret scanning | Gitleaks 8.30.1 (CLI, full git history) |
| Dependency check | pip-audit 2.10.1 (PyPI advisory data) |
| IaC and config scanning | Checkov 3.4.14 (Terraform, Dockerfile, GitHub Actions, Azure Pipelines), Terraform 1.17.3 `fmt` and `validate` |
| Vulnerability scanning and SBOM | Trivy 0.77.0 (filesystem, image, CycloneDX) |
| DAST | OWASP ZAP 2.17.1 baseline scan (`zap-baseline.py`) |
| CI/CD | GitHub Actions; Azure Pipelines YAML templates with an environment approval |
| Cloud target | Azure App Service (Linux), Log Analytics, managed identity, Entra ID auth (`hashicorp/azurerm ~> 4.81`) |
| Docs | Architecture decision records, runbook, SVG diagrams generated by Python |

## Features demonstrated

- **Gates that block, proven on every run.** [`scripts/self-test.sh`](scripts/self-test.sh) copies [`examples/insecure/`](examples/insecure/) to a temp folder, runs each gate script with the same config, and fails unless each gate exits 1 with the expected rule ID (`generic-api-key`, `PYSEC-`/`GHSA-`, `CKV_AZURE_14` and `CKV_DOCKER_3`, `CVE-`, ZAP `10021`).
- **Secret scan of the whole history**, values redacted: `gitleaks git --redact` with `fetch-depth: 0` ([`gate-secrets.sh`](scripts/gate-secrets.sh)). The only allowlist is the fixture folder ([`gitleaks.toml`](security/gitleaks.toml)).
- **Deliberate thresholds, written down**: Trivy fails on CRITICAL/HIGH with a fix (`ignore-unfixed`), reports everything else ([`trivy.yaml`](security/trivy.yaml)); ZAP fails only on rules marked `FAIL` ([`zap-rules.tsv`](security/zap-rules.tsv)); Checkov exceptions are inline `#checkov:skip=ID:reason` ([`infra/terraform/main.tf`](infra/terraform/main.tf)).
- **Exceptions that expire**: [`security/trivy-ignore.yaml`](security/trivy-ignore.yaml) takes entries with a statement and `expired_at`; it is empty.
- **Supply-chain hygiene in the pipeline itself**: every downloaded binary is checked against a SHA-256 in [`install-tools.sh`](scripts/install-tools.sh); Python tools and app dependencies install with `--require-hashes`; actions pinned to major versions; `permissions: contents: read`; `persist-credentials: false`.
- **Hardened image and runtime**: multi-stage build, pip and `ensurepip` removed, numeric non-root user, `HEALTHCHECK`; the DAST job runs it with `--read-only --cap-drop ALL --security-opt no-new-privileges` ([`gate-dast.sh`](scripts/gate-dast.sh)).
- **Security headers tested twice**: unit tests assert every header on every response ([`test_app.py`](app/tests/test_app.py)); ZAP checks them on the running container.
- **SBOM as a release artifact**: CycloneDX from the scanned image, shipped with the image and `SHA256SUMS` in the release candidate.
- **One decision, readable**: [`quality_gate.py`](scripts/quality_gate.py) turns all job results and reports into a PASS/BLOCKED table in the run summary.
- **Same gates for Azure DevOps**: [`security-gates.yml`](pipelines/azure-devops/templates/security-gates.yml) stage template, nine job templates, and a release stage behind an environment approval.
- **Reproducible diagrams**: [`build_diagrams.py`](docs/diagrams/build_diagrams.py) generates every SVG; no binary assets.

## CI/CD pipeline

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/pipeline-dark.svg">
  <img src="docs/images/pipeline-light.svg" alt="Pipeline: pull_request, push to main and workflow_dispatch start unit-tests, secret-scan, dependency-scan, iac-scan and gate-self-test in parallel. build follows unit-tests; trivy and dast follow build. quality-gate needs all eight jobs; release runs on main only. The Azure Pipelines templates mirror this with a SecurityGates stage, an environment approval and a Release stage, and are not run by this repository." width="100%">
</picture>

| Job | What it checks | Why it matters | File |
|---|---|---|---|
| Unit tests | `pip install --require-hashes`, pytest (endpoints, input validation, headers on every response, no cookies) | Behaviour and headers are correct before anything is built | [`unit-tests.sh`](scripts/unit-tests.sh) |
| Secret scan | Gitleaks over every commit; fails on any finding | A secret deleted in a later commit is still leaked | [`gate-secrets.sh`](scripts/gate-secrets.sh), [`gitleaks.toml`](security/gitleaks.toml) |
| Dependency check | pip-audit on both lock files; fails on any known vulnerability | Vulnerable libraries are stopped before they are installed anywhere | [`gate-dependencies.sh`](scripts/gate-dependencies.sh) |
| IaC scan | `terraform fmt -check`, `validate`; Checkov on Terraform, Dockerfile, workflow and Azure Pipelines YAML | Public endpoints, weak TLS, root containers and risky pipeline settings are caught in review | [`gate-iac.sh`](scripts/gate-iac.sh), [`checkov.yaml`](security/checkov.yaml) |
| Build | `docker build --pull`, check non-root user, `docker save` | One image file is scanned, tested and released | [`build-image.sh`](scripts/build-image.sh) |
| Trivy | Repository lock files and the image; CycloneDX SBOM | OS and library CVEs with a fix block the release; SBOM answers "are we affected?" | [`gate-trivy.sh`](scripts/gate-trivy.sh), [`trivy.yaml`](security/trivy.yaml) |
| DAST | ZAP baseline against the container (read-only, no capabilities) | Checks what the running app actually sends | [`gate-dast.sh`](scripts/gate-dast.sh), [`zap-rules.tsv`](security/zap-rules.tsv) |
| Gate self-test | Every gate against `examples/insecure/`; must block each one | Proves the gates block, so a silently broken gate cannot pass | [`self-test.sh`](scripts/self-test.sh) |
| Quality gate | Needs all eight jobs; PASS/BLOCKED summary | The one required check for merging to `main` | [`quality_gate.py`](scripts/quality_gate.py) |
| Release (main only) | Image file + SBOM + `SHA256SUMS` as the release-candidate artifact | Only an artifact that passed every gate is released | [`ci.yml`](.github/workflows/ci.yml) |

Workflow defaults: `permissions: contents: read` for every job, no secrets, PR runs cancelled by a newer push, runs on `main` never cancelled, action major versions and tool versions pinned. Reports from every gate are uploaded as `reports-*` artifacts, also when a gate fails.

<details>
<summary><strong>Security, governance and other considerations</strong> (by Well-Architected pillar)</summary>

### Security

- Shift left: every check runs before merge, on the pull request, and again on `main`.
- CI holds no secrets and no cloud credentials; the workflow token can only read the repository.
- Scanner downloads are checksum-verified; Python packages install only with matching hashes.
- Secret values are redacted in Gitleaks logs and reports.
- The image has no package installer at runtime and runs as UID 10001; the scan runs it with a read-only root filesystem and no Linux capabilities.
- The Azure target enforces HTTPS, TLS 1.3, Entra ID sign-in and a managed identity, and accepts only images pinned by digest.

### Reliability

- Gates are deterministic: pinned tool versions, pinned ZAP image, thresholds limited to findings that have a fix.
- Trivy database downloads retry with back-off; the ZAP image falls back to a second registry.
- The self-test turns a broken gate into a red build instead of a silent pass.
- Each gate job uploads its reports even when it fails, so failures can be diagnosed from the run.

### Cost optimization

- Runs on free GitHub-hosted runners for a public repository; no paid scanners or licenses.
- The Azure sample defaults to one `P0v3` instance; zone redundancy and three instances are one variable each.
- Release bundles and reports expire (14-30 days) instead of accumulating.

### Operational excellence

- One script per gate and one config per tool; GitHub Actions and Azure Pipelines call the same scripts.
- Every exception sits next to its reason (inline skip, ignore file with expiry, rules file comment).
- The quality-gate summary tells a reviewer what blocked and why without opening logs.
- ADRs record why each threshold and tool was chosen; the runbook covers local runs, a blocked PR and Azure DevOps setup.

### Performance efficiency

- Independent gates run in parallel; only Trivy and ZAP wait for the image.
- The image is built once and passed between jobs as a file.
- The ZAP spider is capped at one minute; the API is small enough that this covers every route.

</details>

<details>
<summary><strong>Design decisions</strong></summary>

| # | Decision | Main reason |
|---|---|---|
| [0001](docs/adr/0001-gates-in-the-pull-request.md) | Gates in the pull request, as shared scripts, with a self-test | Findings reach the author in minutes; GitHub and Azure DevOps cannot drift |
| [0002](docs/adr/0002-gitleaks-cli-not-action.md) | Gitleaks CLI with a pinned checksum, not the Gitleaks action | No license key, runs anywhere, download fails closed |
| [0003](docs/adr/0003-thresholds-and-ignore-unfixed.md) | Block fixable CRITICAL/HIGH; ZAP FAIL rules only; inline Checkov skips; tag-pinned base with `apk upgrade` | Gates fail only on things the team can fix, so nobody switches them off |
| [0004](docs/adr/0004-sbom-cyclonedx-from-image.md) | CycloneDX SBOM from the built image, with Trivy | Lists what ships, with the tool already in the pipeline |
| [0005](docs/adr/0005-zap-baseline-not-full-scan.md) | ZAP baseline (passive) in every PR, not a full active scan | Fast and repeatable enough to gate every change |

</details>

<details>
<summary><strong>Project structure</strong></summary>

```text
.
├── .github/
│   ├── workflows/ci.yml            # all gates, quality gate, release (main)
│   └── pull_request_template.md
├── app/                            # fleet-status API
│   ├── fleet_status/               # Flask app, security headers
│   ├── tests/                      # pytest
│   ├── Dockerfile                  # multi-stage, non-root, no pip at runtime
│   ├── gunicorn.conf.py
│   ├── pyproject.toml
│   └── requirements*.in / *.txt    # inputs and hash-locked outputs
├── security/                       # one config per scanner
│   ├── gitleaks.toml  checkov.yaml  trivy.yaml  trivy-ignore.yaml  zap-rules.tsv
│   └── ci-tools.in / ci-tools.txt  # Checkov + pip-audit, hash-locked
├── scripts/                        # one script per gate, used by every pipeline
│   ├── install-tools.sh            # pinned, checksum-verified tool install
│   ├── unit-tests.sh  build-image.sh
│   ├── gate-secrets.sh  gate-dependencies.sh  gate-iac.sh  gate-trivy.sh  gate-dast.sh
│   ├── self-test.sh                # every gate must block examples/insecure/
│   ├── quality_gate.py             # PASS/BLOCKED decision and summary
│   └── lib.sh
├── examples/insecure/              # fixtures that must fail (fake secret, old libs, bad IaC, bare page)
├── infra/                          # Azure App Service target (Terraform), validated not deployed
├── pipelines/azure-devops/         # azure-pipelines.yml + templates/ (same gates, not run here)
└── docs/
    ├── RUNBOOK.md                  # run locally, see a block, set up Azure DevOps
    ├── adr/                        # architecture decision records
    ├── diagrams/build_diagrams.py  # generates the SVGs
    └── images/                     # animated SVG diagrams, dark and light
```

</details>

<details>
<summary><strong>Run it yourself</strong></summary>

The full guide is [docs/RUNBOOK.md](docs/RUNBOOK.md): (A) run the app and every gate locally, (B) open a pull request that the gates block, (C) set up the Azure Pipelines templates in a new Azure DevOps project. Short version, on Linux, WSL or GitHub Codespaces with Python 3.13 and Docker:

```bash
python3 -m venv .venv && source .venv/bin/activate
bash scripts/install-tools.sh                 # Gitleaks, Trivy, Terraform, Checkov, pip-audit
bash scripts/unit-tests.sh
bash scripts/gate-secrets.sh && bash scripts/gate-dependencies.sh && bash scripts/gate-iac.sh
bash scripts/build-image.sh && bash scripts/gate-trivy.sh fs && bash scripts/gate-trivy.sh image fleet-status-image.tar
bash scripts/gate-dast.sh image fleet-status:ci
bash scripts/self-test.sh                     # every gate must block examples/insecure/
```

</details>

<details>
<summary><strong>Limitations and next steps</strong></summary>

**Limitations**

- **The Azure Pipelines templates are not executed by this repository's CI.** They call the same scripts as the GitHub Actions workflow, which runs on every pull request here; they are checked for valid YAML and scanned by Checkov.
- **Nothing is deployed.** The Terraform for Azure App Service is formatted, validated and scanned, never applied. The release job produces an artifact; it does not push to a registry.
- **Passive DAST only.** The ZAP baseline does not send attacks, so injection, authentication and business-logic flaws are out of scope.
- **CI tools are not scanned.** Checkov and pip-audit are hash-locked but their own dependencies are not audited; they run in CI only and never ship.
- **Base image pinned by tag, not digest** (see ADR 0003); builds pick up Alpine fixes but are not bit-for-bit reproducible.
- **Linux x86_64 only** for the pinned tool binaries.
- **Merge blocking needs a repository setting**: `Quality gate` must be marked as a required status check (runbook B1).

**Next steps**

- Push the release image to GHCR with the `GITHUB_TOKEN`, deploy it to App Service by digest, and sign it and attest the SBOM with cosign.
- Renovate or Dependabot for lock files, the base image digest and tool versions.
- Upload Gitleaks, Trivy and Checkov results as SARIF to GitHub code scanning.
- A scheduled ZAP full scan or API scan against an OpenAPI definition, outside the PR path.
- A Trivy misconfiguration or Semgrep SAST gate for application code.

**At 10× scale** (for example 30 services): the gate scripts and `security/` configs become a versioned shared repository consumed as a reusable workflow and as Azure Pipelines templates from `resources.repositories`; exceptions are reviewed by a security champion per team; SBOMs go to Dependency-Track so a new CVE can be matched to every running service in minutes.

</details>

## License

MIT

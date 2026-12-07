# DevSecOps Secure Pipeline

A CI/CD pipeline that deploys a small web app to Azure with Terraform, and stops any change that leaks a secret, adds risky code, uses a vulnerable library, weakens an Azure setting or makes the live website less secure.

[![ci](https://github.com/gaurangpatni/devsecops-secure-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/gaurangpatni/devsecops-secure-pipeline/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-blue)

> Portfolio project with a sample app. The GitHub checks run on every pull request here. The Azure DevOps pipeline and the Azure deployment are written and validated, and every gate was tested locally (results below); the end-to-end Azure run is done by following [the runbook](docs/RUNBOOK.md) in your own subscription.

## Business case

**Scenario:** a robotaxi company in Berlin runs fleet-operations software on Azure: services that report vehicle state to the remote-operations team. Several software teams ship changes every day. The pipeline runs unit tests; nothing else is checked before release. Partners and auditors ask for evidence of security testing and for a list of the components in each release.

**The problem.** Leaked secrets, vulnerable libraries and misconfigured infrastructure reach production and are found in an audit, not in review.

**Why it costs the business**

- **Late, expensive fixes.** A problem found months after release is fixed under deadline pressure, by someone who no longer has the change in mind.
- **Audit findings.** There is no record that a release was checked for secrets, known vulnerabilities or insecure settings, so findings and evidence requests pile up.
- **Exposure window.** A leaked key or a library with a public exploit is live from release until someone happens to notice.
- **No component inventory.** When a new vulnerability is announced, nobody can answer "are we affected?" without digging by hand.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/current-state-dark.svg">
  <img src="docs/images/current-state-light.svg" alt="Current state: an engineer pushes a change, the pipeline only runs unit tests, the code is released to Azure App Service, and weeks to months later an audit finds a cloud access key in git history, a library with a published vulnerability, a web app that accepts plain HTTP and FTP, responses without security headers, and no list of components." width="100%">
</picture>

## Solution

One pipeline takes every change from GitHub to Azure, and six security gates sit on the way. A change that fails any gate never reaches Azure.

- **Six gates, each with a clear rule.** Gitleaks (secrets), Bandit (risky Python code), pip-audit and Trivy (vulnerable libraries), Checkov (Azure settings in Terraform) and OWASP ZAP (the live website). What each one checks and why is in the [gate table](#cicd-pipeline).
- **Infrastructure as code.** Terraform creates the Azure resources: an App Service plan on the free tier and a web app, set up securely in code (HTTPS only, TLS 1.3, no FTP).
- **A person approves every change to Azure.** The plan is saved, reviewed, approved, and then exactly that plan is applied.
- **No secrets anywhere.** The pipeline signs in to Azure with workload identity federation: a short-lived token per run, nothing stored.
- **Its own build machine.** A small Ubuntu VM with every tool installed once, at pinned versions with checked downloads. One self-hosted job is free in Azure DevOps.
- **A component list with every run.** A CycloneDX SBOM answers "are we affected?" when the next vulnerability is announced.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/solution-dark.svg">
  <img src="docs/images/solution-light.svg" alt="Solution: engineer, Azure DevOps pipeline, six security gates (Gitleaks, Bandit, pip-audit, Trivy, Checkov, ZAP), an approval, then Azure App Service. A change with a vulnerable library is stopped by pip-audit and nothing is deployed. Each gate was shown to block a deliberately bad change." width="100%">
</picture>

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
  <img src="docs/images/architecture-light.svg" alt="Architecture: the GitHub repository triggers the Azure DevOps pipeline and GitHub Actions. Azure DevOps sends jobs to a self-hosted agent, an Ubuntu VM in Azure with pytest, Gitleaks, Bandit, pip-audit, Trivy, Checkov, ZAP, Terraform and the Azure CLI. The service connection gives the agent a short-lived token. The agent keeps Terraform state in a storage account, and applies, deploys and scans the fleet-status web app on an F1 App Service plan. The dev environment requires approval before Apply." width="100%">
</picture>

| Part | What it is | Code |
|---|---|---|
| App | `fleet-status`, a small Flask API (status page, `/health`, `/vehicles`): no database, no login, no cookies, strict security headers on every response; 12 unit tests | [`app/`](app/) |
| Azure resources | Resource group, App Service plan **F1** (free), Linux web app on Python 3.12: HTTPS only, TLS 1.3, FTP and basic auth off, health check, managed identity, 7 days of logs | [`infra/`](infra/) |
| Terraform state | Storage account with shared keys off; the pipeline signs in with Entra ID | [runbook Part C](docs/RUNBOOK.md#part-c-create-storage-for-terraforms-memory) |
| Pipeline | Azure DevOps, 5 stages, runs on the self-hosted agent | [`azure-pipelines.yml`](azure-pipelines.yml) |
| Build machine | Ubuntu 24.04 VM (`Standard_B2ats_v2`) in the `Default` agent pool, tools at pinned versions | [runbook Part D-F](docs/RUNBOOK.md#part-d-create-the-build-machine) |
| Scanner settings | Gitleaks allowlist, ZAP scan plan | [`security/`](security/) |
| GitHub checks | Same tests and gates on GitHub's machines, plus a quality gate check | [`ci.yml`](.github/workflows/ci.yml) |

## Tech stack

| Area | Tools |
|---|---|
| App | Python 3.12, Flask 3.1, pytest 9; Gunicorn on App Service |
| Infrastructure as code | Terraform 1.17.3, `hashicorp/azurerm ~> 4.81`, state in Azure Storage |
| Cloud | Azure App Service (Linux, F1), Azure Storage, Azure Virtual Machines, Microsoft Entra ID |
| CI/CD | Azure Pipelines (YAML, environments and approvals, self-hosted agent), GitHub Actions |
| Secret scanning | Gitleaks 8.30.1 |
| Code scanning (SAST) | Bandit 1.9.4 |
| Library scanning (SCA) and SBOM | pip-audit 2.10.1, Trivy 0.77.0 (CycloneDX) |
| IaC scanning | Checkov 3.4.14, `terraform fmt` and `validate` |
| Web scanning (DAST) | OWASP ZAP 2.17.1, Automation Framework |
| Identity | Workload identity federation (OIDC), no stored secrets |

## Features demonstrated

- **Plan, approve, apply.** The Plan stage saves the plan and the provider lock file as an artifact; Apply waits on the `dev` environment's approval and applies exactly that file ([`azure-pipelines.yml`](azure-pipelines.yml)).
- **Pull requests can't change Azure.** They run Checks and Plan only; Apply, Deploy and Scan run on `main`.
- **Secretless sign-in end to end.** `AzureCLI@2` hands the service connection's identity to Terraform through OIDC (`ARM_USE_OIDC`, `ARM_OIDC_AZURE_SERVICE_CONNECTION_ID`); the state backend uses Entra ID with shared keys turned off.
- **Every gate shows its result in one run.** Gates run with `succeededOrFailed()`, so a developer sees all problems at once; any failure still stops the stage.
- **Exceptions written next to the code.** The 8 Checkov exceptions are inline `#checkov:skip=ID:reason` lines in [`infra/main.tf`](infra/main.tf), each one a real limit of the free plan or of a public read-only API.
- **Checked tool downloads.** Gitleaks, Trivy, ZAP and Terraform are verified against published SHA-256 checksums before they run, on the build machine and on GitHub.
- **Security headers tested twice.** The unit tests check every header on every response; ZAP checks them on the live site ([`app/app.py`](app/app.py)).
- **Zero-knowledge runbook.** Every step says what to do, why, and how to check it worked, with links to the official docs ([`docs/RUNBOOK.md`](docs/RUNBOOK.md)).
- **Reproducible diagrams.** [`build_diagrams.py`](docs/diagrams/build_diagrams.py) generates every animated SVG; no binary images.

## CI/CD pipeline

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/pipeline-dark.svg">
  <img src="docs/images/pipeline-light.svg" alt="Pipeline: push to main and pull requests start stage 1 Checks (unit tests, gates 1 to 5, SBOM), stage 2 Plan (terraform init, plan, save the plan), stage 3 Apply (wait for approval, apply the saved plan), stage 4 Deploy (zip the app, deploy to App Service) and stage 5 Scan (wait for /health, ZAP gate 6, save the report). Pull requests run stages 1 and 2 only. GitHub Actions runs tests and gates 1 to 5 and ZAP in parallel, then a quality gate." width="100%">
</picture>

### What each gate means, and why it's there

| Gate | Tool | What it checks | Why it matters | Stops the run when |
|---|---|---|---|---|
| 1. Secrets | Gitleaks | Passwords, keys and tokens in the code, in **every commit** ever made | A key deleted in a later commit is still in the history, readable by anyone with the repository | Any secret is found (values are hidden in the log) |
| 2. Risky code | Bandit | Our own Python code for dangerous patterns, such as running shell commands built from user input | These are the mistakes that let an attacker run commands on the server | Any finding in app code |
| 3. Vulnerable libraries | pip-audit | Every library in `requirements.txt` against the Python Packaging Advisory Database | Most code in an app is other people's code; a known hole in a library is the easiest way in | Any known vulnerability |
| 4. Vulnerable libraries, second check | Trivy | The same libraries against Trivy's own database, which also writes the SBOM | Two databases catch more than one; the SBOM records exactly what shipped | A High or Critical vulnerability that has a fixed version |
| 5. Infrastructure settings | `terraform fmt`/`validate`, Checkov | The Terraform for insecure Azure settings: plain HTTP, old TLS, FTP, missing logs | A wrong setting is caught in review, before the resource exists | Any failed check that isn't a written exception |
| 6. Live website | OWASP ZAP | The deployed site, as a browser sees it: security headers, cookies, error pages | Some problems only exist once the app is running on its real host | Any Medium or High alert |

Unit tests run before the gates; a failing test stops the run too. The **SBOM** (`sbom.cdx.json`, CycloneDX) is saved with every run and is not a gate.

### Stages

| Stage | What happens | Runs on |
|---|---|---|
| 1. Checks | Unit tests, gates 1-5, SBOM | pull requests and `main` |
| 2. Plan | `terraform init` with remote state, `terraform plan -out=tfplan`, saved as an artifact | pull requests and `main` |
| 3. Apply | Waits for approval on the `dev` environment, then `terraform apply tfplan` | `main` only |
| 4. Deploy | Zips `app/`, deploys with `AzureWebApp@1`; App Service installs `requirements.txt` | `main` only |
| 5. Scan | Waits for `/health`, then gate 6 (ZAP) against `https://<app>.azurewebsites.net`; report saved | `main` only |

On GitHub, [`ci.yml`](.github/workflows/ci.yml) runs the unit tests and gates 1-5, and ZAP against a copy of the app started on the runner, in parallel. A **Quality gate** job passes only if both passed; it is the check to require for merging into `main`.

### Local results

Every gate was run with the pipeline's exact commands on a clean copy of this repository, then on one deliberately bad change each, to prove it blocks. The same gates pass in this repository's GitHub checks.

| Check | This repository | Deliberately bad change | Result on the bad change |
|---|---|---|---|
| Unit tests (pytest) | 12 passed | — | — |
| Gate 1, Gitleaks | no leaks found | fake AWS access key in `app/settings.py` | blocked: 1 leak, `aws-access-token` |
| Gate 2, Bandit | 0 issues | `subprocess` call with `shell=True` | blocked: `B602`, `B404` |
| Gate 3, pip-audit | no known vulnerabilities | `urllib3==1.26.4` added | blocked: 20 known vulnerabilities |
| Gate 4, Trivy | no High or Critical vulnerabilities (in GitHub CI); SBOM written (CycloneDX, 7 libraries) | `urllib3==1.26.4` added | not run: Trivy's database download was unavailable in the local test environment |
| Gate 5, Terraform + Checkov | fmt and validate OK; Checkov 12 passed, 0 failed, 8 skipped (each skip has a reason) | `https_only = false` | blocked: `CKV_AZURE_14` |
| Gate 6, ZAP | passed (1 Low: the local dev server's `Server` header) | security headers removed | blocked: `CSP Header Not Set`, `Missing Anti-clickjacking Header` (Medium) |
| `actionlint` on `ci.yml` | no errors | — | — |

<details>
<summary><strong>Security, governance and other considerations</strong> (by Well-Architected pillar)</summary>

### Security

- Shift left: gates 1-5 run on every pull request, before review; gate 6 runs on every deployment.
- No secrets: workload identity federation for Azure, Entra ID for the Terraform state, shared keys off on the state storage.
- Least privilege: the state role (Storage Blob Data Contributor) is scoped to one storage account; the GitHub workflow token can only read the repository.
- The service connection is not open to all pipelines; each pipeline is permitted by a person.
- The build machine accepts SSH only from the owner's IP; the agent makes outgoing connections only.
- The web app: HTTPS only, TLS 1.3, FTP and basic-auth publishing off, strict security headers, managed identity.

### Reliability

- Pinned tool and provider versions, and a saved plan with its lock file, make runs repeatable.
- The Scan stage waits for `/health` (up to 5 minutes) because the free plan sleeps when idle.
- Terraform state is locked during a run, so two runs can't overwrite each other.

### Cost optimization

- Free tiers throughout: App Service F1, 1 self-hosted parallel job, VM hours on an Azure free account, GitHub Actions for public repositories.
- Clean-up is three resource-group deletions ([runbook Part L](docs/RUNBOOK.md#part-l-costs-and-clean-up)).

### Operational excellence

- One pipeline file, one GitHub workflow, two scanner settings files; no wrapper scripts to maintain.
- Every exception sits next to its reason; ADRs record why each tool and threshold was chosen.
- Reports (SBOM, ZAP, plan) are saved with each run, also when a gate fails.

### Performance efficiency

- Tools are installed once on the build machine, so a run doesn't download them again.
- The ZAP spider is capped at one minute; the API is small enough that this covers every route.

</details>

<details>
<summary><strong>Design decisions</strong></summary>

| # | Decision | Main reason |
|---|---|---|
| [0001](docs/adr/0001-self-hosted-agent-on-a-small-vm.md) | Self-hosted agent on a small Azure VM | Free, no hosted-job grant needed, tools installed once |
| [0002](docs/adr/0002-code-deploy-to-app-service-free-plan.md) | Deploy the code to App Service F1, no containers | No cost, nothing extra to build or store |
| [0003](docs/adr/0003-the-six-gates-and-their-thresholds.md) | Six gates, each with a written "stop" rule | Gates block only what a developer can fix, so nobody switches them off |
| [0004](docs/adr/0004-workload-identity-and-approval.md) | Workload identity federation; approval before Apply | No secret to leak; a person sees every change to Azure first |
| [0005](docs/adr/0005-pinned-versions.md) | Pin every tool and provider version | Same result on every machine; updates are deliberate |

</details>

<details>
<summary><strong>Project structure</strong></summary>

```text
.
├── app/                         # fleet-status API
│   ├── app.py                   # Flask app and security headers
│   ├── requirements.txt         # pinned libraries (gates 3 and 4 check these)
│   ├── pytest.ini
│   └── tests/test_app.py        # 12 unit tests
├── infra/                       # Terraform: resource group, F1 plan, web app
│   ├── main.tf  variables.tf  outputs.tf  versions.tf
├── security/
│   ├── gitleaks.toml            # gate 1 settings
│   └── zap-plan.yaml            # gate 6 scan plan
├── azure-pipelines.yml          # the full pipeline (Azure DevOps)
├── .github/workflows/ci.yml     # same checks on GitHub + quality gate
└── docs/
    ├── RUNBOOK.md               # build and run it yourself, from zero
    ├── adr/                     # design decisions
    ├── diagrams/build_diagrams.py
    └── images/                  # animated SVG diagrams, dark and light
```

</details>

<details>
<summary><strong>Run it yourself</strong></summary>

Follow [docs/RUNBOOK.md](docs/RUNBOOK.md). It starts from three free accounts and takes about 2 hours the first time:

1. Fork this repository.
2. Create storage for the Terraform state (Azure Cloud Shell, 3 commands).
3. Create the build machine and install the tools (each with its reason and a check).
4. Join it to Azure DevOps, create the service connection and the `dev` approval.
5. Set `appName` and `stateStorageAccount` in `azure-pipelines.yml` and run the pipeline.
6. Watch each gate block a bad change on a throwaway pull request.
7. Clean up with three commands.

</details>

<details>
<summary><strong>Limitations and next steps</strong></summary>

**Limitations**

- **Free plan limits:** F1 has 60 CPU minutes a day, no Always On, one instance and no zone redundancy (each Checkov skip in `infra/main.tf` says which).
- **Passive DAST only:** the ZAP baseline sends no attacks, so injection, authentication and logic flaws are out of scope.
- **One build machine:** one job at a time, and the VM is patched by its owner.
- **Contributor on the subscription:** the service connection needs it because Terraform creates the resource group.
- **Trivy's blocking test** (a bad change) was not run, because its database download was unavailable in the local test environment; Trivy passes on this repository in GitHub CI.

**Next steps**

- Dependabot or Renovate for `requirements.txt` and tool versions.
- Upload Gitleaks, Bandit, Trivy and Checkov results as SARIF to GitHub code scanning.
- A scheduled ZAP full scan outside the deployment path.
- Pre-create the app's resource group and scope the service connection to it.
- A second environment (`prod`) with its own approval, reusing the same stages.

**At 10× scale** (for example 30 services): the stages become a shared Azure Pipelines template in its own repository, used by every service; a small pool of agents built from one VM image replaces the single VM; SBOMs go to Dependency-Track so a new vulnerability can be matched to every running service in minutes.

</details>

## License

MIT

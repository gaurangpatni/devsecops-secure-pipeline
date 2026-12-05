# Runbook: run the gates, see them block, use them in Azure DevOps

> **What has been run where.** The GitHub Actions workflow (`.github/workflows/ci.yml`) runs every gate on every pull request in this repository. **Part C (Azure DevOps) has not been executed by this repository's CI**: the templates call the same scripts, and the steps below follow the current Azure DevOps UI, but check each expected result as you go and use the troubleshooting table if something differs.

## Contents

- [Before you start](#before-you-start)
- [Part A. Run the app and every gate locally](#part-a-run-the-app-and-every-gate-locally)
- [Part B. See the gates block a bad change](#part-b-see-the-gates-block-a-bad-change)
- [Part C. Run the same gates in Azure DevOps](#part-c-run-the-same-gates-in-azure-devops)
- [Teardown](#teardown)
- [Troubleshooting](#troubleshooting)

## Before you start

| What | Why |
|---|---|
| A GitHub account with your copy of this repository (public) | Parts B and C. GitHub Actions is free for public repositories. |
| A Linux x86_64 terminal with **Python 3.13**, **Docker**, `git` and `curl` | Part A. The tool binaries are pinned for Linux x86_64. On Windows use WSL 2 (Ubuntu); on a Mac use GitHub Codespaces. |
| (Part C only) A Microsoft account | To create a free Azure DevOps organization. No Azure subscription is needed. |

**Easiest option: GitHub Codespaces.** On your repository page click **Code > Codespaces > Create codespace on main**. It has Docker, git and curl. If `python3 --version` shows something other than 3.13, the app tests still run; the tool installs need 3.13 only for the hash-locked scanner file, see the troubleshooting table.

**Conventions:** lines starting with `#` inside a code block are comments. Every step shows the command and the **expected result**. Run all commands from the repository root.

---

## Part A. Run the app and every gate locally

### A1. Get the code and create a virtual environment

```bash
git clone https://github.com/<your-user>/devsecops-secure-pipeline.git
cd devsecops-secure-pipeline
python3 -m venv .venv
source .venv/bin/activate
python --version
```

**Expected:** `Python 3.13.x`. Your prompt starts with `(.venv)`.

### A2. Install the scanners

```bash
bash scripts/install-tools.sh
```

**What it does:** downloads Gitleaks 8.30.1, Trivy 0.77.0 and Terraform 1.17.3 into `.tools/bin`, checks each file against a SHA-256 written in the script, then installs Checkov 3.4.14 and pip-audit 2.10.1 into the venv from `security/ci-tools.txt` (hash-locked).

**Expected:** the last lines print the versions, for example `8.30.1`, `Version: 0.77.0`, `Terraform v1.17.3`, `3.4.14`, `pip-audit 2.10.1`. Add the tools to your shell:

```bash
export PATH="$PWD/.tools/bin:$PATH"
```

### A3. Unit tests and the app

```bash
bash scripts/unit-tests.sh
```

**Expected:** `17 passed`. To try the app itself:

```bash
cd app && gunicorn --config gunicorn.conf.py "fleet_status:create_app()" &
cd ..
sleep 2
curl -i http://127.0.0.1:8080/api/v1/vehicles/rt-0001
kill %1
```

**Expected:** `HTTP/1.1 200 OK`, headers including `Content-Security-Policy: default-src 'none'; ...`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, and a JSON body for vehicle `rt-0001`.

### A4. Source gates

```bash
bash scripts/gate-secrets.sh
bash scripts/gate-dependencies.sh
bash scripts/gate-iac.sh
bash scripts/gate-trivy.sh fs
```

**Expected**, one line per gate at the end of its output:

| Gate | Expected result line |
|---|---|
| Secrets | `[PASS] Secret scan (Gitleaks): no secrets in any commit` |
| Dependencies | `No known vulnerabilities found` then `[PASS] Dependency check (pip-audit)...` |
| IaC | `Success! The configuration is valid.`, then Checkov `Failed checks: 0` for dockerfile, terraform, github_actions and azure_pipelines (terraform shows `Skipped checks: 5`, the inline skips with reasons), then `[PASS] IaC scan (Checkov)...` |
| Trivy fs | a table per lock file with `Total: 0`, then `[PASS] Trivy filesystem (Trivy)...` |

Reports are in `reports/`.

### A5. Build the image, scan it, run the DAST scan

```bash
bash scripts/build-image.sh
bash scripts/gate-trivy.sh image fleet-status-image.tar
bash scripts/gate-dast.sh image fleet-status:ci
```

**Expected:**

- Build: ends with `user=10001:10001` and the size of `fleet-status-image.tar`.
- Trivy image: `Detected OS family="alpine"`, a table with `Total: 0` for the OS packages and the Python packages, `[PASS] Trivy image (Trivy)...`, and `reports/sbom.cdx.json` exists.
- DAST: the script starts the container read-only with no capabilities, waits for `healthy`, pulls `ghcr.io/zaproxy/zaproxy:2.17.1` (about 1.5 GB the first time), and ZAP prints a list of `PASS:` rules ending in a line like `FAIL-NEW: 0 FAIL-INPROG: 0 WARN-NEW: 0 ... PASS: 6x`, then `[PASS] DAST (OWASP ZAP baseline)...`. Open `reports/zap/zap-report.html` in a browser for the full report.

### A6. Gate self-test

```bash
bash scripts/self-test.sh
```

**Expected:** each gate prints `[FAIL] ...` for its own run (that is the gate blocking), followed by the self-test verdict `[PASS] <gate>: blocked as expected (exit 1, matched '<rule>')`. The final table has five `PASS` rows and the last line is `Self-test passed: every gate blocked its insecure fixture.` Without Docker, run `bash scripts/self-test.sh secrets dependencies iac trivy`.

### A7. The quality-gate summary (optional)

```bash
GATE_UNIT_TESTS=success GATE_SECRET_SCAN=success GATE_DEPENDENCY_SCAN=success GATE_IAC_SCAN=success \
GATE_BUILD=success GATE_TRIVY=success GATE_DAST=success GATE_SELF_TEST=success \
python3 scripts/quality_gate.py reports
```

**Expected:** `**Quality gate: PASSED.**` and a table with a findings column per gate. Change one value to `failure` to see `BLOCKED by: ...` and exit code 1.

---

## Part B. See the gates block a bad change

### B1. Make the quality gate a required check (once)

1. Make sure CI has run at least once on `main` (the **Actions** tab shows a green `ci` run). GitHub only offers checks it has seen.
2. **Settings > Rules > Rulesets > New ruleset > New branch ruleset.**
3. Name: `main`. Enforcement status: **Active**. Target branches: **Add target > Include default branch**.
4. Tick **Require a pull request before merging** and **Require status checks to pass**. Under the latter click **Add checks**, type `Quality gate` and select it.
5. **Create**.

**Expected:** the ruleset is listed as Active. From now on a PR cannot be merged unless `Quality gate` passed.

### B2. Open a pull request that adds a leaked secret and insecure code

In Codespaces or your local clone:

```bash
git switch -c demo/blocked-change
cp examples/insecure/secrets/app-settings.env app/settings.env
cp examples/insecure/python/requirements.txt.fixture app/requirements-legacy.txt
cp examples/insecure/terraform/main.tf infra/terraform/legacy.tf
git add app/settings.env app/requirements-legacy.txt infra/terraform/legacy.tf
git commit -m "demo: change the gates must block"
git push -u origin demo/blocked-change
```

On GitHub, click **Compare & pull request**, then **Create pull request**. (Without a terminal: on GitHub use **Add file > Create new file**, name it `app/settings.env`, paste the content of `examples/insecure/secrets/app-settings.env`, choose **Create a new branch** and **Propose changes**.)

### B3. What fails and where

Open the PR's **Checks** tab after about five minutes.

| Job | Result | What you see |
|---|---|---|
| Secret scan (Gitleaks) | failed | `RuleID: generic-api-key`, `File: app/settings.env`, `Secret: REDACTED` |
| Dependency check (pip-audit) | passed | it audits `app/requirements.txt` and `requirements-dev.txt` only; the new file is not one of them |
| Trivy (filesystem, image, SBOM) | failed | `app/requirements-legacy.txt` table with `CRITICAL`/`HIGH` CVEs for `pyyaml`, `jinja2`, `requests` and their fixed versions |
| IaC scan (Terraform + Checkov) | failed | `terraform validate` passes, then Checkov lists `CKV_AZURE_14`, `CKV_AZURE_15`, `CKV_AZURE_78` ... for `azurerm_linux_web_app.insecure` |
| Gate self-test | passed | the gates still block their fixtures |
| Quality gate | failed | the run **Summary** shows `Quality gate: BLOCKED by: Secret scan (Gitleaks), IaC scan (Terraform + Checkov), Trivy (filesystem + image)` |
| Release candidate | not run | it only runs on `main` |

The PR page shows **Merging is blocked** because the required check failed.

### B4. Clean up the demo

Close the pull request **without merging** and click **Delete branch**. Do not merge it: the secret would enter `main`'s history and the secret scan would fail on every later run until history is rewritten.

---

## Part C. Run the same gates in Azure DevOps

> Not executed by this repository's CI. Free tier: Microsoft-hosted parallel jobs for a new organization may need a free grant request (see the troubleshooting table).

### C1. Create an organization and a project

1. Go to <https://dev.azure.com> and sign in with a Microsoft account.
2. **New organization** (or use an existing one). Accept the terms.
3. **New project**: name `fleet-status`, visibility **Private**, **Create**.

**Expected:** an empty project with Boards, Repos, Pipelines in the left menu.

### C2. Bring in the code

Either import it into Azure Repos:

1. **Repos > Files > Import a repository**. Clone URL: `https://github.com/<your-user>/devsecops-secure-pipeline.git`. **Import**.

or keep it on GitHub and connect it in C4 (choose **GitHub** as the source; Azure DevOps installs the Azure Pipelines GitHub App on the repository you pick).

**Expected (import):** Repos shows the same files as GitHub, including `pipelines/azure-devops/`.

### C3. Create the release environment with an approval

1. **Pipelines > Environments > New environment**. Name: `fleet-status-release`. Resource: **None**. **Create**.
2. In the environment, click **⋮ (More actions) > Approvals and checks > +** (or **Add check**), choose **Approvals**, add yourself as approver, **Create**.

**Expected:** the environment lists one check, "Approval".

### C4. Create the pipeline

1. **Pipelines > Pipelines > New pipeline** (or **Create pipeline**).
2. **Where is your code?** **Azure Repos Git** (or **GitHub**), then pick the repository.
3. **Configure your pipeline:** **Existing Azure Pipelines YAML file**. Branch `main`, path `/pipelines/azure-devops/azure-pipelines.yml`. **Continue**.
4. Review the YAML, then **Run**.

**Expected:** the run page shows two stages, **Security gates** and **Release candidate**.

### C5. What each stage shows

| Stage | Jobs | What you see |
|---|---|---|
| Security gates | Unit tests, Secret scan, Dependency check, IaC scan, Build image, Trivy, DAST, Gate self-test, Quality gate | Each job log shows the same `[PASS] ...` lines as Part A. The **Tests** tab shows pytest and Checkov results. **Extensions** (or **Summary**) shows the quality-gate table. Artifacts: `image`, `sbom`, `reports-*`. |
| Release candidate | Release candidate (deployment job) | Waits with **Review**: approve it. Then publishes `release-candidate` (image, SBOM, `SHA256SUMS`). Runs only on `main` and only if every gate passed. |

The first run may ask you to **Permit** the pipeline to use the `fleet-status-release` environment; click **View > Permit**.

### C6. Block pull requests in Azure Repos (optional)

**Repos > Branches > main > ⋮ > Branch policies > Build Validation > +**, pick the pipeline, **Policy requirement: Required**. A PR into `main` now needs the Security gates stage to pass. Repeat Part B there to see it block.

---

## Teardown

| What | How |
|---|---|
| Local tools, venv and reports | `deactivate; rm -rf .venv .tools reports fleet-status-image.tar` |
| Local Docker images | `docker rmi fleet-status:ci ghcr.io/zaproxy/zaproxy:2.17.1` |
| Codespace | github.com/codespaces > **⋯ > Delete** (free hours are counted while it exists) |
| Demo branch and PR | Close without merging, delete the branch (B4) |
| Ruleset | Settings > Rules > Rulesets > `main` > delete (only if you no longer want merge blocking) |
| Azure DevOps project | Project settings > Overview > **Delete** |

Nothing in this repository creates billed cloud resources. If you applied `infra/terraform` by hand, run `terraform destroy` (see `infra/README.md`).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `binary tools are pinned for Linux x86_64 only` | Running on macOS or ARM | Use Codespaces or WSL 2 on x86_64 |
| `checksum mismatch for https://...` | The downloaded file differs from the pinned release | Do not bypass it. Re-run once (corrupted download); if it repeats, check the project's release page and update version and SHA-256 together |
| `ERROR: Hashes are required in --require-hashes mode` or a wheel not found while installing `security/ci-tools.txt` | Python is not 3.13 | Use Python 3.13 (`actions/setup-python` does this in CI); in Codespaces install it with `sudo apt-get install python3.13 python3.13-venv` or use `uv venv --python 3.13` |
| `pip-audit not found` / `checkov not found` | venv not active | `source .venv/bin/activate` |
| `gitleaks not found` | `.tools/bin` not on PATH | `export PATH="$PWD/.tools/bin:$PATH"` |
| Trivy: `could not download the Trivy vulnerability database` | Registry rate limit or network | The script retries four times; re-run the job later |
| DAST: `container did not become healthy` | The app failed to start | Read `reports/app-container.log`; run `docker run --rm -p 8080:8080 fleet-status:ci` to see the error |
| DAST: `could not pull the ZAP image` | Both registries unreachable | Re-run; check `docker pull ghcr.io/zaproxy/zaproxy:2.17.1` by hand |
| DAST: `zap-baseline.py exited with 3` | ZAP itself failed (permissions on `reports/zap`, network) | Read `reports/zap.log`; the script sets the folder to `0777` for ZAP's user |
| Scripts fail with `Permission denied` | Called as `./scripts/x.sh` after a web upload (no execute bit) | Call them as `bash scripts/x.sh`, as the pipelines do |
| GitHub shows a secret-scanning alert for `examples/insecure/secrets/app-settings.env` | The fixture is fake on purpose | Close the alert as **Used in tests** |
| `Quality gate` not offered in the ruleset | CI has not run on `main` yet | Run the workflow once (**Actions > ci > Run workflow**), then add the check |
| Azure DevOps: `No hosted parallelism has been purchased or granted` | New organizations need a free grant | Request it at <https://aka.ms/azpipelines-parallelism-request> (takes a few business days) or use a self-hosted agent |
| Azure DevOps: Release stage `waiting for permission` | Environment not yet permitted | Run page > **View > Permit** |
| Azure DevOps: `docker: command not found` | Not a Microsoft-hosted Ubuntu agent | Keep `vmImage: ubuntu-latest` or install Docker on your agent |

# Azure Pipelines templates

The same security gates as `.github/workflows/ci.yml`, as reusable Azure Pipelines templates.

**Not executed by this repository's CI.** GitHub Actions runs the gates on every pull request here. These files are YAML-checked (parsed in local verification, scanned by Checkov in CI) and call the exact same scripts; [docs/RUNBOOK.md part C](../../docs/RUNBOOK.md#part-c-run-the-same-gates-in-azure-devops) sets them up in a new Azure DevOps project.

| GitHub Actions job | Azure Pipelines template | Command (identical in both) |
|---|---|---|
| `unit-tests` | `templates/job-unit-tests.yml` | `bash scripts/unit-tests.sh` |
| `secret-scan` | `templates/job-secret-scan.yml` | `bash scripts/gate-secrets.sh` |
| `dependency-scan` | `templates/job-dependency-scan.yml` | `bash scripts/gate-dependencies.sh` |
| `iac-scan` | `templates/job-iac-scan.yml` | `bash scripts/gate-iac.sh` |
| `build` | `templates/job-build.yml` | `bash scripts/build-image.sh` |
| `trivy` | `templates/job-trivy.yml` | `bash scripts/gate-trivy.sh fs` and `image` |
| `dast` | `templates/job-dast.yml` | `bash scripts/gate-dast.sh image` |
| `gate-self-test` | `templates/job-gate-self-test.yml` | `bash scripts/self-test.sh ...` |
| `quality-gate` | `templates/job-quality-gate.yml` | `python3 scripts/quality_gate.py` |
| `release` (main) | `Release` stage in `azure-pipelines.yml` | bundle image + SBOM + SHA256SUMS |

Shared steps: `templates/steps-setup.yml` (checkout, Python, `scripts/install-tools.sh`) and `templates/steps-publish-reports.yml`. `templates/security-gates.yml` puts all gate jobs in one stage, so a pipeline needs one line to include them.

**Differences, all in reporting, none in the gates:** Azure DevOps also shows pytest and Checkov JUnit results in its Tests tab (`PublishTestResults@2`), and the release stage waits for an approval on the `fleet-status-release` environment, which is configured in the Azure DevOps UI rather than in YAML.

**Using the templates in another repository:** copy `scripts/`, `security/` and `pipelines/azure-devops/` to the repository root and adjust `security/*` and the default paths in the scripts (`app/`, `infra/terraform/`).

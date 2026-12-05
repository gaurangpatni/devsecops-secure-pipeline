# examples/insecure: fixtures the gates must block

Everything in this folder is insecure **on purpose**. It is the input of the `gate-self-test` CI job, which proves that each gate fails when it should. Nothing here is built, installed or deployed.

| Fixture | Gate that must block it | Expected evidence in the log |
|---|---|---|
| `secrets/app-settings.env` | Gitleaks | rule `generic-api-key` |
| `python/requirements.txt.fixture` | pip-audit, Trivy filesystem | `PYSEC-` / `GHSA-` IDs, `CVE-` IDs |
| `terraform/main.tf` | Checkov | `CKV_AZURE_14` (HTTP allowed), TLS 1.0, FTP, remote debugging |
| `docker/Dockerfile` | Checkov | `CKV_DOCKER_3` (runs as root), `:latest`, no health check |
| `web/index.html` | OWASP ZAP baseline | rule `10021` and other FAIL rules (no security headers, server version) |

**The secret is fake.** `FLEET_DB_PASSWORD=gate-selftest-...` was made up for this repository. It is not and never was a credential for anything. If GitHub secret scanning raises an alert for it, close the alert as "used in tests".

**Why the main scans do not fail on this folder.** `security/gitleaks.toml`, `security/checkov.yaml` and `security/trivy.yaml` exclude `examples/insecure/`. `scripts/self-test.sh` copies the fixtures to a temporary folder outside that path and runs the same scripts with the same config files, so the exclusion cannot hide the same content anywhere else in the repository.

**Why the requirements file ends in `.fixture`.** So that GitHub's dependency graph, Dependabot and anyone running `pip install -r` do not treat it as a real manifest. The self-test copies it to `requirements.txt` before scanning.

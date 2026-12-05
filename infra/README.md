# infra/terraform: Azure target for fleet-status

The Azure App Service (Linux, container) that the released image would run on.

**Status: validated, not deployed.** CI runs `terraform fmt -check`, `terraform validate` (no backend, no Azure login) and Checkov on this folder. Nothing here is applied by CI, and the repository needs no Azure subscription.

| Resource | Security setting | Checkov |
|---|---|---|
| `azurerm_linux_web_app` | HTTPS only, TLS 1.3 (site and SCM), FTP off, basic-auth publishing off, remote debugging off | passes |
| | Entra ID sign-in required (`auth_settings_v2`, anonymous calls get 401) | CKV_AZURE_13 passes |
| | user-assigned managed identity, health check `/healthz`, HTTP logs, failed-request tracing | passes |
| | image must be pinned by `@sha256` digest (variable validation) | n/a |
| `azurerm_service_plan` | `P0v3`, 1 instance, no zone redundancy (cost) | CKV_AZURE_212, 225 skipped inline with reason |
| `azurerm_monitor_diagnostic_setting` | HTTP, console and app logs to Log Analytics (30 days) | n/a |

Three inline skips on the web app explain themselves next to the resource: no mutual TLS client certificates (callers use Entra ID tokens), no Azure Files mount (stateless), public endpoint (behind Entra ID sign-in; private endpoint needs a VNet).

## Applying it by hand (optional, billed)

Prerequisites: an Azure subscription, an Entra ID app registration for the API, and the release image pushed to a registry (for example GHCR) so it has a digest.

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # fill in name_suffix, container_image (@sha256:...), entra ids
az login
terraform init
terraform plan -out=tfplan
terraform apply tfplan
terraform output app_url
```

A `P0v3` plan is billed per hour while it exists. Tear down with `terraform destroy`, or delete the resource group shown by `terraform output resource_group_name`.

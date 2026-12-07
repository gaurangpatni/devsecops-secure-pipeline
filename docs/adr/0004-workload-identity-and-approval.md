# 0004: Sign in to Azure with workload identity federation, change Azure only after approval

**Status:** Accepted

## Context

The pipeline creates and changes Azure resources. A stored client secret can leak, has to be rotated, and works from anywhere. A pipeline that applies every change automatically lets a mistake reach Azure without a person looking.

## Decision

- **Service connection** `azure-fleet-status`: Azure Resource Manager, app registration with **workload identity federation**. Each run gets a short-lived token; no secret exists. `AzureCLI@2` passes the identity to Terraform (`ARM_USE_OIDC=true`, `ARM_OIDC_AZURE_SERVICE_CONNECTION_ID`, `ARM_OIDC_REQUEST_TOKEN=$(System.AccessToken)`).
- **Terraform state** in its own storage account with shared keys turned off. The identity has **Storage Blob Data Contributor** on that one account; the backend signs in with Entra ID (`use_azuread_auth=true`).
- **Plan, then approve, then apply.** The Plan stage saves the plan file and the provider lock file. The Apply stage is a deployment job on the `dev` environment, which has an approval check; it applies exactly that saved plan.
- **Pull requests** run Checks and Plan only.
- The service connection is not open to all pipelines; each pipeline is permitted once by a person.

## Consequences

- Nothing to leak or rotate; a token copied from a log stops working within the hour.
- The approver sees what will change before it changes.
- The identity has Contributor on the subscription because Terraform creates the resource group. A tighter setup would pre-create the group and scope the role to it.

## Alternatives considered

- **Client secret service connection:** simpler to explain, but a long-lived secret.
- **Apply on every merge without approval:** faster, but no human check on infrastructure changes.

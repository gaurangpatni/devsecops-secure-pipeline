# 0002: Deploy the code to App Service on the free plan, no containers

**Status:** Accepted

## Context

The app is a small Flask API. It needs to run somewhere public so the ZAP gate can test it the way a user reaches it. The project should cost nothing to run and use only tools its author works with today, so no Docker or Kubernetes.

## Decision

- Terraform creates one resource group, one Linux App Service plan on the **F1** (free) tier and one web app running Python 3.12.
- The pipeline zips the `app/` folder and deploys it with `AzureWebApp@1`. App Service installs `requirements.txt` itself (`SCM_DO_BUILD_DURING_DEPLOYMENT=true`) and starts the app with Gunicorn.
- The web app is set up securely in code: HTTPS only, TLS 1.3 minimum, FTP and basic-auth publishing off, HTTP/2, a health check on `/health`, and logs kept for 7 days.

## Consequences

- No cost, and nothing to build or store between stages except a zip file.
- F1 limits: 60 CPU minutes a day, no Always On (the app sleeps when idle, so the Scan stage waits for `/health`), one instance, no zone redundancy. Each Checkov finding these limits cause is skipped inline in `infra/main.tf` with its reason.
- Library versions are pinned in `requirements.txt` and checked by gates 3 and 4 before the zip is made, so App Service installs exactly what was scanned.

## Alternatives considered

- **Container on App Service or Container Apps:** reproducible down to the OS, but needs Docker and a registry.
- **A paid plan (B1 or higher):** removes the F1 limits; one variable change (`sku_name`) when needed.

# The Azure resources for fleet-status: one resource group, one free
# App Service plan and one web app. That is all the app needs to run, and
# enough for Checkov to check real security settings before anything is
# created.

provider "azurerm" {
  features {}
}

# A resource group is a folder in Azure. Deleting it deletes everything in it,
# which makes clean-up one command.
resource "azurerm_resource_group" "app" {
  name     = "rg-${var.app_name}"
  location = var.location
}

# The plan is the server the app runs on. F1 is the free tier: shared CPU,
# 60 CPU minutes a day, no cost.
resource "azurerm_service_plan" "app" {
  name                = "asp-${var.app_name}"
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
  os_type             = "Linux"
  sku_name            = "F1"

  #checkov:skip=CKV_AZURE_211:Free plan has no "production" size; this is a demo app.
  #checkov:skip=CKV_AZURE_212:The free plan cannot run more than one instance.
  #checkov:skip=CKV_AZURE_225:Zone redundancy needs a paid Premium plan.
}

resource "azurerm_linux_web_app" "app" {
  name                = var.app_name
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
  service_plan_id     = azurerm_service_plan.app.id

  # Answer only over HTTPS; plain HTTP is redirected.
  https_only = true

  # No usernames or passwords for uploading code: the pipeline deploys with
  # its Microsoft Entra identity instead.
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false

  # The app gets its own identity in Microsoft Entra ID, ready for when it
  # needs to reach other Azure services without a password.
  identity {
    type = "SystemAssigned"
  }

  site_config {
    always_on           = false # the free plan does not offer Always On
    minimum_tls_version = "1.3" # refuse old, weak versions of TLS
    ftps_state          = "Disabled"
    http2_enabled       = true

    # App Service calls /health every minute and records whether the app
    # answers, so you can see its health in the portal and alert on it.
    health_check_path                 = "/health"
    health_check_eviction_time_in_min = 10

    application_stack {
      python_version = "3.12"
    }
  }

  app_settings = {
    # Tell App Service to run "pip install -r requirements.txt" after each
    # deployment, so the pipeline only uploads the source code.
    SCM_DO_BUILD_DURING_DEPLOYMENT = "true"
  }

  # Keep web server logs and detailed errors for 7 days, so a failed request
  # can be investigated.
  logs {
    detailed_error_messages = true
    failed_request_tracing  = true

    http_logs {
      file_system {
        retention_in_days = 7
        retention_in_mb   = 35
      }
    }
  }

  #checkov:skip=CKV_AZURE_214:Always On is not available on the free plan.
  #checkov:skip=CKV_AZURE_13:Public read-only API by design; there is nothing to sign in to.
  #checkov:skip=CKV_AZURE_17:Client certificates would block normal browsers and ZAP from the public API.
  #checkov:skip=CKV_AZURE_88:No file storage is used; the app keeps no files.
  #checkov:skip=CKV_AZURE_222:The public site is the product; access from the internet is required.
}

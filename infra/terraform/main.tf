# Azure target for the fleet-status container: Azure App Service (Linux, container).
#
# Static sample. CI runs `terraform fmt`, `terraform validate` and Checkov on it
# but never applies it, and it needs no Azure account to check. Deploying it by
# hand is optional and described in infra/README.md.

locals {
  name = "fleet-status-${var.environment}"
  tags = merge({
    app         = "fleet-status"
    environment = var.environment
    managed-by  = "terraform"
  }, var.tags)
}

resource "azurerm_resource_group" "this" {
  name     = "rg-${local.name}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_log_analytics_workspace" "this" {
  name                = "log-${local.name}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = local.tags
}

resource "azurerm_service_plan" "this" {
  #checkov:skip=CKV_AZURE_212:Demo runs one instance to keep cost low. Set instance_count = 3 for production.
  #checkov:skip=CKV_AZURE_225:Zone redundancy needs 2+ instances. Set zone_redundant = true with instance_count = 3 for production.
  name                   = "asp-${local.name}"
  location               = azurerm_resource_group.this.location
  resource_group_name    = azurerm_resource_group.this.name
  os_type                = "Linux"
  sku_name               = var.sku_name
  worker_count           = var.instance_count
  zone_balancing_enabled = var.zone_redundant
  tags                   = local.tags
}

# The app runs as its own identity, so it can later pull from a private
# registry or read Key Vault without a stored password.
resource "azurerm_user_assigned_identity" "app" {
  name                = "id-${local.name}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

resource "azurerm_linux_web_app" "this" {
  #checkov:skip=CKV_AZURE_17:Callers authenticate with Entra ID tokens (auth_settings_v2); mutual TLS client certificates are not used.
  #checkov:skip=CKV_AZURE_88:Stateless API; nothing is written to disk, so no Azure Files mount is needed.
  #checkov:skip=CKV_AZURE_222:Public endpoint protected by Entra ID sign-in. Private endpoint needs a VNet; see Limitations in README.
  name                                           = "app-${local.name}-${var.name_suffix}"
  location                                       = azurerm_resource_group.this.location
  resource_group_name                            = azurerm_resource_group.this.name
  service_plan_id                                = azurerm_service_plan.this.id
  https_only                                     = true
  public_network_access_enabled                  = true
  client_certificate_enabled                     = false
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false
  tags                                           = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  site_config {
    always_on                         = true
    http2_enabled                     = true
    minimum_tls_version               = "1.3"
    scm_minimum_tls_version           = "1.3"
    ftps_state                        = "Disabled"
    remote_debugging_enabled          = false
    health_check_path                 = "/healthz"
    health_check_eviction_time_in_min = 5

    application_stack {
      docker_registry_url = var.registry_url
      docker_image_name   = var.container_image
    }
  }

  app_settings = {
    WEBSITES_PORT                       = "8080"
    WEBSITES_ENABLE_APP_SERVICE_STORAGE = "false"
  }

  # Every request must carry a valid Entra ID token; anonymous calls get 401.
  auth_settings_v2 {
    auth_enabled           = true
    require_authentication = true
    unauthenticated_action = "Return401"

    active_directory_v2 {
      client_id            = var.entra_client_id
      tenant_auth_endpoint = "https://login.microsoftonline.com/${var.entra_tenant_id}/v2.0"
    }

    login {
      token_store_enabled = false
    }
  }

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
}

# Platform logs (HTTP, console, app) go to Log Analytics.
resource "azurerm_monitor_diagnostic_setting" "app" {
  name                       = "diag-to-log-analytics"
  target_resource_id         = azurerm_linux_web_app.this.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  enabled_log {
    category = "AppServiceHTTPLogs"
  }

  enabled_log {
    category = "AppServiceConsoleLogs"
  }

  enabled_log {
    category = "AppServiceAppLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}

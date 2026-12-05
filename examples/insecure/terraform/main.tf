# Gate self-test fixture for Checkov: the same kind of App Service as
# infra/terraform, with the protections removed. Never deployed.

resource "azurerm_service_plan" "insecure" {
  name                = "asp-insecure"
  location            = "westeurope"
  resource_group_name = "rg-insecure"
  os_type             = "Linux"
  sku_name            = "F1"
}

resource "azurerm_linux_web_app" "insecure" {
  name                = "app-insecure"
  location            = "westeurope"
  resource_group_name = "rg-insecure"
  service_plan_id     = azurerm_service_plan.insecure.id
  https_only          = false

  site_config {
    minimum_tls_version      = "1.0"
    ftps_state               = "AllAllowed"
    remote_debugging_enabled = true
  }
}

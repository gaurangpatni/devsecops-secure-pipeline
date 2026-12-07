output "app_url" {
  description = "Address of the running app. The pipeline's ZAP scan uses it."
  value       = "https://${azurerm_linux_web_app.app.default_hostname}"
}

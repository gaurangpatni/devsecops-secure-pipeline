output "app_url" {
  description = "HTTPS URL of the web app."
  value       = "https://${azurerm_linux_web_app.this.default_hostname}"
}

output "resource_group_name" {
  description = "Resource group that holds everything; delete it to tear down."
  value       = azurerm_resource_group.this.name
}

variable "app_name" {
  description = "Name of the web app. It becomes https://<app_name>.azurewebsites.net, so it must be unique across all of Azure."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$", var.app_name))
    error_message = "Use 3-40 characters: lowercase letters, numbers and hyphens, not starting or ending with a hyphen."
  }
}

variable "location" {
  description = "Azure region for everything this code creates."
  type        = string
  default     = "centralindia"
}

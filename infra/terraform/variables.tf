variable "location" {
  description = "Azure region for all resources."
  type        = string
  default     = "westeurope"
}

variable "environment" {
  description = "Short environment name used in resource names and tags."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment must be dev, test or prod."
  }
}

variable "name_suffix" {
  description = "Short unique suffix for the web app name, which must be globally unique (it becomes <name>.azurewebsites.net)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,8}$", var.name_suffix))
    error_message = "name_suffix must be 3-8 lowercase letters or digits."
  }
}

variable "sku_name" {
  description = "App Service plan SKU. P0v3 is the smallest SKU that supports zone redundancy and production features."
  type        = string
  default     = "P0v3"
}

variable "instance_count" {
  description = "Number of instances. Use 3 for production together with zone_redundant = true."
  type        = number
  default     = 1
}

variable "zone_redundant" {
  description = "Spread instances across availability zones (needs instance_count >= 2)."
  type        = bool
  default     = false
}

variable "registry_url" {
  description = "Registry that holds the image, as a URL."
  type        = string
  default     = "https://ghcr.io"
}

variable "container_image" {
  description = "Image name in the registry, pinned by digest, for example <owner>/fleet-status@sha256:<digest> from the CI release job."
  type        = string

  validation {
    condition     = can(regex("@sha256:[0-9a-f]{64}$", var.container_image))
    error_message = "container_image must be pinned by digest (name@sha256:...), so only the scanned image can run."
  }
}

variable "entra_client_id" {
  description = "Client ID of the Entra ID app registration that protects the API."
  type        = string
}

variable "entra_tenant_id" {
  description = "Entra ID tenant ID."
  type        = string
}

variable "tags" {
  description = "Extra tags merged into the default tags."
  type        = map(string)
  default     = {}
}

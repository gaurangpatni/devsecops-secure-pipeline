terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.81"
    }
  }
}

provider "azurerm" {
  features {}
  # CI only runs fmt, validate and Checkov; it never signs in to Azure.
  # Registration of resource providers is a one-time admin step.
  resource_provider_registrations = "none"
}

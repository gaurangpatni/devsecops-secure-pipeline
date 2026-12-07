# Which Terraform and which Azure provider this code was written for.
# Pinning them means a new release cannot change what "apply" does without
# someone choosing to upgrade.
terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.81"
    }
  }

  # Terraform keeps a "state" file: its record of what it created. It lives
  # in an Azure storage account so every pipeline run sees the same record.
  # The account details are passed in by the pipeline (terraform init
  # -backend-config=...), so nothing about your subscription is stored here.
  backend "azurerm" {}
}

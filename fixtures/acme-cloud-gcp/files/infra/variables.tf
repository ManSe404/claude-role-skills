variable "project_id" {
  type    = string
  default = "larkspur-shop-prod"
}

variable "region" {
  type    = string
  default = "europe-west1"
}

variable "domain" {
  type        = string
  description = "The shop's public domain, set per environment"
}

locals {
  prefix   = "larkspur-prod"
  registry = "${var.region}-docker.pkg.dev/${var.project_id}/larkspur-images"
}

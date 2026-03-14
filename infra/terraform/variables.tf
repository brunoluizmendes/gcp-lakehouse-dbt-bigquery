variable "project_id" {
  type        = string
  description = "GCP project used for the demo deployment."
}

variable "region" {
  type        = string
  description = "GCP region for compute and scheduler resources."
  default     = "us-central1"
}

variable "environment" {
  type        = string
  description = "Environment suffix."
  default     = "dev"
}

variable "project_id" {
  type        = string
  description = "GCP project used for the demo deployment."

  validation {
    condition     = length(trimspace(var.project_id)) > 0
    error_message = "project_id must not be empty."
  }
}

variable "region" {
  type        = string
  description = "GCP region for compute and scheduler resources."
  default     = "us-central1"

  validation {
    condition     = length(trimspace(var.region)) > 0
    error_message = "region must not be empty."
  }
}

variable "environment" {
  type        = string
  description = "Environment suffix used in resource naming."
  default     = "dev"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.environment))
    error_message = "environment must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "solution_name" {
  type        = string
  description = "Base solution name used to derive resource names when explicit overrides are not provided."
  default     = "gcp-lakehouse"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.solution_name))
    error_message = "solution_name must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "enable_service_apis" {
  type        = bool
  description = "Whether the module should explicitly enable the required GCP APIs."
  default     = true
}

variable "enable_observability" {
  type        = bool
  description = "Whether the Pub/Sub to BigQuery observability pipeline should be created."
  default     = true
}

variable "bucket_name" {
  type        = string
  description = "Optional override for the artifacts bucket name."
  default     = null
  nullable    = true

  validation {
    condition = var.bucket_name == null || can(
      regex("^[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]$", var.bucket_name)
    )
    error_message = "bucket_name must be a valid GCS bucket name when provided."
  }
}

variable "bucket_location" {
  type        = string
  description = "Storage bucket location. Defaults to the selected region."
  default     = null
  nullable    = true
}

variable "bucket_force_destroy" {
  type        = bool
  description = "Whether Terraform may delete non-empty buckets."
  default     = false
}

variable "raw_dataset_id" {
  type        = string
  description = "Optional override for the raw dataset id."
  default     = null
  nullable    = true

  validation {
    condition = var.raw_dataset_id == null || can(
      regex("^[A-Za-z_][A-Za-z0-9_]{0,1023}$", var.raw_dataset_id)
    )
    error_message = "raw_dataset_id must be a valid BigQuery dataset id when provided."
  }
}

variable "analytics_dataset_id" {
  type        = string
  description = "Optional override for the analytics dataset id."
  default     = null
  nullable    = true

  validation {
    condition = var.analytics_dataset_id == null || can(
      regex("^[A-Za-z_][A-Za-z0-9_]{0,1023}$", var.analytics_dataset_id)
    )
    error_message = "analytics_dataset_id must be a valid BigQuery dataset id when provided."
  }
}

variable "ops_dataset_id" {
  type        = string
  description = "Optional override for the ops dataset id."
  default     = null
  nullable    = true

  validation {
    condition = var.ops_dataset_id == null || can(
      regex("^[A-Za-z_][A-Za-z0-9_]{0,1023}$", var.ops_dataset_id)
    )
    error_message = "ops_dataset_id must be a valid BigQuery dataset id when provided."
  }
}

variable "event_table_id" {
  type        = string
  description = "Optional override for the BigQuery table receiving pipeline events."
  default     = "pipeline_events"

  validation {
    condition = length(
      regexall("^[A-Za-z_][A-Za-z0-9_]{0,127}$", var.event_table_id)
    ) > 0
    error_message = "event_table_id must be a valid BigQuery table id."
  }
}

variable "pubsub_topic_name" {
  type        = string
  description = "Optional override for the orchestration topic used by Cloud Scheduler."
  default     = null
  nullable    = true

  validation {
    condition = var.pubsub_topic_name == null || can(
      regex("^[A-Za-z][A-Za-z0-9-_.~+%]{2,254}$", var.pubsub_topic_name)
    )
    error_message = "pubsub_topic_name must be a valid Pub/Sub topic name when provided."
  }
}

variable "event_pubsub_topic_name" {
  type        = string
  description = "Optional override for the operational events topic."
  default     = null
  nullable    = true

  validation {
    condition = var.event_pubsub_topic_name == null || can(
      regex("^[A-Za-z][A-Za-z0-9-_.~+%]{2,254}$", var.event_pubsub_topic_name)
    )
    error_message = "event_pubsub_topic_name must be a valid Pub/Sub topic name when provided."
  }
}

variable "event_subscription_name" {
  type        = string
  description = "Optional override for the Pub/Sub subscription that writes events to BigQuery."
  default     = null
  nullable    = true

  validation {
    condition = var.event_subscription_name == null || can(
      regex("^[A-Za-z][A-Za-z0-9-_.~+%]{2,254}$", var.event_subscription_name)
    )
    error_message = "event_subscription_name must be a valid Pub/Sub subscription name when provided."
  }
}

variable "scheduler_name" {
  type        = string
  description = "Optional override for the Cloud Scheduler job name."
  default     = null
  nullable    = true

  validation {
    condition = var.scheduler_name == null || can(
      regex("^[A-Za-z][A-Za-z0-9-]{2,499}$", var.scheduler_name)
    )
    error_message = "scheduler_name must be a valid Cloud Scheduler job name when provided."
  }
}

variable "scheduler_description" {
  type        = string
  description = "Description attached to the Cloud Scheduler job."
  default     = "Hourly orchestration trigger for the lakehouse demo."
}

variable "scheduler_schedule" {
  type        = string
  description = "Cron expression for the Cloud Scheduler job."
  default     = "0 * * * *"

  validation {
    condition     = length(trimspace(var.scheduler_schedule)) > 0
    error_message = "scheduler_schedule must not be empty."
  }
}

variable "scheduler_time_zone" {
  type        = string
  description = "Time zone used by the Cloud Scheduler job."
  default     = "UTC"

  validation {
    condition     = length(trimspace(var.scheduler_time_zone)) > 0
    error_message = "scheduler_time_zone must not be empty."
  }
}

variable "scheduler_payload" {
  type        = string
  description = "JSON payload sent by the Scheduler job to Pub/Sub."
  default     = "{\"job\":\"gcp-lakehouse\"}"
}

variable "labels" {
  type        = map(string)
  description = "Additional labels applied to supported resources."
  default     = {}
}

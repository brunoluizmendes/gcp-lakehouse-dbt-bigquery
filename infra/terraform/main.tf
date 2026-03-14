provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_storage_bucket" "artifacts" {
  name          = "${var.project_id}-${var.environment}-lakehouse-raw"
  location      = var.region
  force_destroy = true
}

resource "google_bigquery_dataset" "raw" {
  dataset_id = "raw_${var.environment}"
  location   = var.region
}

resource "google_bigquery_dataset" "analytics" {
  dataset_id = "analytics_${var.environment}"
  location   = var.region
}

resource "google_bigquery_dataset" "ops" {
  dataset_id = "ops_${var.environment}"
  location   = var.region
}

resource "google_cloud_scheduler_job" "hourly" {
  name        = "gcp-lakehouse-${var.environment}"
  description = "Hourly orchestration trigger"
  schedule    = "0 * * * *"
  time_zone   = "UTC"
  pubsub_target {
    topic_name = "projects/${var.project_id}/topics/gcp-lakehouse"
    data       = base64encode("{\"job\": \"gcp-lakehouse\"}")
  }
}

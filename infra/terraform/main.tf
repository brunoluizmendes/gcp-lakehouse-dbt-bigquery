locals {
  required_services = toset([
    "bigquery.googleapis.com",
    "cloudscheduler.googleapis.com",
    "pubsub.googleapis.com",
    "storage.googleapis.com",
  ])
  name_prefix              = "${var.solution_name}-${var.environment}"
  artifact_bucket          = coalesce(var.bucket_name, "${var.project_id}-${local.name_prefix}-raw")
  bucket_location          = coalesce(var.bucket_location, var.region)
  raw_dataset_id           = coalesce(var.raw_dataset_id, "raw_${var.environment}")
  analytics_dataset_id     = coalesce(var.analytics_dataset_id, "analytics_${var.environment}")
  ops_dataset_id           = coalesce(var.ops_dataset_id, "ops_${var.environment}")
  orchestration_topic_name = coalesce(var.pubsub_topic_name, local.name_prefix)
  event_topic_name         = coalesce(var.event_pubsub_topic_name, "${local.name_prefix}-events")
  event_subscription_name  = coalesce(var.event_subscription_name, "${local.name_prefix}-events-bq")
  pubsub_service_agent     = "service-${data.google_project.current.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
  common_labels = merge(var.labels, {
    environment = var.environment
    managed_by  = "terraform"
    solution    = var.solution_name
  })
  pipeline_events_schema = jsonencode([
    { name = "event_id", type = "STRING", mode = "REQUIRED" },
    { name = "run_id", type = "STRING", mode = "REQUIRED" },
    { name = "pipeline_name", type = "STRING", mode = "REQUIRED" },
    { name = "environment", type = "STRING", mode = "REQUIRED" },
    { name = "event_type", type = "STRING", mode = "REQUIRED" },
    { name = "entity", type = "STRING", mode = "REQUIRED" },
    { name = "status", type = "STRING", mode = "REQUIRED" },
    { name = "attempt", type = "INTEGER", mode = "REQUIRED" },
    { name = "duration_ms", type = "INTEGER", mode = "REQUIRED" },
    { name = "payload_json", type = "STRING", mode = "REQUIRED" },
    { name = "timestamp", type = "TIMESTAMP", mode = "REQUIRED" },
  ])
}

provider "google" {
  project = var.project_id
  region  = var.region
}

data "google_project" "current" {
  project_id = var.project_id
}

resource "google_project_service" "required" {
  for_each           = var.enable_service_apis ? local.required_services : toset([])
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_storage_bucket" "artifacts" {
  name                        = local.artifact_bucket
  location                    = local.bucket_location
  force_destroy               = var.bucket_force_destroy
  uniform_bucket_level_access = true
  labels                      = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset" "raw" {
  dataset_id = local.raw_dataset_id
  location   = var.region
  labels     = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset" "analytics" {
  dataset_id = local.analytics_dataset_id
  location   = var.region
  labels     = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset" "ops" {
  dataset_id = local.ops_dataset_id
  location   = var.region
  labels     = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_bigquery_table" "pipeline_events" {
  count               = var.enable_observability ? 1 : 0
  dataset_id          = google_bigquery_dataset.ops.dataset_id
  table_id            = var.event_table_id
  deletion_protection = false
  labels              = local.common_labels
  schema              = local.pipeline_events_schema

  time_partitioning {
    type  = "DAY"
    field = "timestamp"
  }

  depends_on = [google_bigquery_dataset.ops]
}

resource "google_pubsub_topic" "orchestration" {
  name   = local.orchestration_topic_name
  labels = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_pubsub_topic" "events" {
  count  = var.enable_observability ? 1 : 0
  name   = local.event_topic_name
  labels = local.common_labels

  depends_on = [google_project_service.required]
}

resource "google_bigquery_dataset_iam_member" "pubsub_bigquery_writer" {
  count      = var.enable_observability ? 1 : 0
  dataset_id = google_bigquery_dataset.ops.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${local.pubsub_service_agent}"
}

resource "google_bigquery_dataset_iam_member" "pubsub_bigquery_metadata_viewer" {
  count      = var.enable_observability ? 1 : 0
  dataset_id = google_bigquery_dataset.ops.dataset_id
  role       = "roles/bigquery.metadataViewer"
  member     = "serviceAccount:${local.pubsub_service_agent}"
}

resource "google_pubsub_subscription" "events_to_bigquery" {
  count = var.enable_observability ? 1 : 0
  name  = local.event_subscription_name
  topic = google_pubsub_topic.events[0].id

  bigquery_config {
    table            = "${var.project_id}.${google_bigquery_dataset.ops.dataset_id}.${google_bigquery_table.pipeline_events[0].table_id}"
    use_table_schema = true
    write_metadata   = false
  }

  depends_on = [
    google_bigquery_table.pipeline_events,
    google_bigquery_dataset_iam_member.pubsub_bigquery_writer,
    google_bigquery_dataset_iam_member.pubsub_bigquery_metadata_viewer,
  ]
}

resource "google_cloud_scheduler_job" "hourly" {
  name        = coalesce(var.scheduler_name, local.name_prefix)
  description = var.scheduler_description
  schedule    = var.scheduler_schedule
  time_zone   = var.scheduler_time_zone

  pubsub_target {
    topic_name = google_pubsub_topic.orchestration.id
    data       = base64encode(var.scheduler_payload)
  }

  depends_on = [
    google_storage_bucket.artifacts,
    google_bigquery_dataset.raw,
    google_bigquery_dataset.analytics,
    google_bigquery_dataset.ops,
    google_pubsub_topic.orchestration,
  ]
}

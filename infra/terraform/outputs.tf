output "artifact_bucket_name" {
  description = "Artifacts bucket name."
  value       = google_storage_bucket.artifacts.name
}

output "artifact_bucket_url" {
  description = "Artifacts bucket URL."
  value       = "gs://${google_storage_bucket.artifacts.name}"
}

output "dataset_ids" {
  description = "BigQuery dataset ids created by the module."
  value = {
    raw       = google_bigquery_dataset.raw.dataset_id
    analytics = google_bigquery_dataset.analytics.dataset_id
    ops       = google_bigquery_dataset.ops.dataset_id
  }
}

output "orchestration_pubsub_topic_id" {
  description = "Pub/Sub topic used by the scheduler."
  value       = google_pubsub_topic.orchestration.id
}

output "event_pubsub_topic_id" {
  description = "Operational events topic id."
  value       = var.enable_observability ? google_pubsub_topic.events[0].id : null
}

output "event_pubsub_topic_name" {
  description = "Operational events topic name."
  value       = var.enable_observability ? google_pubsub_topic.events[0].name : null
}

output "event_subscription_id" {
  description = "BigQuery subscription id for operational events."
  value       = var.enable_observability ? google_pubsub_subscription.events_to_bigquery[0].id : null
}

output "event_subscription_name" {
  description = "BigQuery subscription name for operational events."
  value       = var.enable_observability ? google_pubsub_subscription.events_to_bigquery[0].name : null
}

output "event_bigquery_table" {
  description = "Fully qualified BigQuery table receiving pipeline events."
  value       = var.enable_observability ? "${var.project_id}.${google_bigquery_dataset.ops.dataset_id}.${google_bigquery_table.pipeline_events[0].table_id}" : null
}

output "scheduler_job_name" {
  description = "Cloud Scheduler job name."
  value       = google_cloud_scheduler_job.hourly.name
}

output "scheduler_schedule" {
  description = "Cloud Scheduler cron schedule."
  value       = google_cloud_scheduler_job.hourly.schedule
}

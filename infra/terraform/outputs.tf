output "ops_dataset_id" {
  value = google_bigquery_dataset.ops.dataset_id
}

output "artifact_bucket" {
  value = google_storage_bucket.artifacts.name
}

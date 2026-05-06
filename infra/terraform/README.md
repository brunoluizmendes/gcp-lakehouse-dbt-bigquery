# Terraform Baseline

This module provisions the baseline GCP resources used by the demo:

- one GCS bucket for raw and operational artifacts
- three BigQuery datasets: `raw`, `analytics`, and `ops`
- one Pub/Sub topic for scheduler orchestration
- one Cloud Scheduler job that publishes to the orchestration topic
- one dedicated Pub/Sub topic for operational events
- one BigQuery table, `ops.pipeline_events`
- one Pub/Sub subscription that writes operational events directly into that table

## What Is Well Wired Here

The observability path is intentionally separate from orchestration:

- the Scheduler publishes to the orchestration topic
- the application publishes operational events to the events topic
- the events subscription writes those records into `ops.pipeline_events`

The module also enables required APIs, creates the BigQuery schema explicitly, and grants the Pub/Sub service agent the dataset access it needs to write into BigQuery.

## Prerequisites

- Terraform `>= 1.6`
- authenticated Google provider credentials with permission to manage Storage, BigQuery, Pub/Sub, Scheduler, and Service Usage

## Initialize

```bash
terraform -chdir=infra/terraform init -backend=false
```

`-backend=false` is enough for local validation and planning against a project. Add your normal backend configuration when promoting this baseline into a shared environment.

## Validate

```bash
terraform -chdir=infra/terraform fmt -check -recursive
terraform -chdir=infra/terraform validate
```

`make check` runs the same commands after initialization.

## Plan

```bash
terraform -chdir=infra/terraform plan \
  -var='project_id=your-gcp-project' \
  -var='environment=dev'
```

Useful overrides:

- `enable_service_apis`: let the module enable required APIs itself
- `enable_observability`: create or skip the event topic, BigQuery table, and BigQuery subscription as one unit
- `solution_name`: naming prefix for bucket, topics, scheduler, and subscriptions
- `bucket_name`: explicit bucket override when naming must match an existing standard
- `bucket_force_destroy`: keep `false` by default for safer teardown behavior
- `raw_dataset_id`, `analytics_dataset_id`, `ops_dataset_id`: explicit dataset naming
- `pubsub_topic_name`: orchestration topic override
- `event_pubsub_topic_name`, `event_subscription_name`, `event_table_id`: observability naming
- `scheduler_schedule`, `scheduler_time_zone`, `scheduler_payload`: scheduler behavior
- `labels`: extra labels applied to supported resources

## Verification Checklist

After apply, verify:

1. the orchestration topic exists and the Scheduler job points to it
2. the events topic exists separately
3. `ops.pipeline_events` exists with the expected schema
4. the BigQuery subscription points to that table
5. the app is configured with the events topic name, not the orchestration topic name

## Deployment Notes

- Required APIs are enabled in the module so `plan` and `apply` do not depend on undocumented manual setup.
- The BigQuery table schema is explicit and matches the application event envelope.
- The Pub/Sub service agent receives BigQuery dataset permissions explicitly, instead of relying on out-of-band IAM.
- Outputs expose the bucket, dataset ids, orchestration topic, event topic, event subscription, and the fully qualified BigQuery events table.

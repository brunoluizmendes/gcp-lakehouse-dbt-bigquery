# Architecture

## Objective

This repository demonstrates a low-cost GCP lakehouse with explicit contracts between ingestion, validation, transformation, and publish steps. The local path runs on DuckDB so contributors can validate behavior before touching cloud infrastructure.

## Data Flow

1. `ingest` writes synthetic raw JSONL extracts to `artifacts/raw/`.
2. `validate` deduplicates records, enforces required fields, and writes clean CSV seeds to `dbt/runtime_seeds/`.
3. `transform` runs `dbt seed`, `dbt run`, and `dbt test` against local DuckDB.
4. `publish` writes an auditable outbox plus published payloads to `artifacts/published/`.
5. Every operational event is written locally to `artifacts/ops/pipeline_events.jsonl` and published to Pub/Sub for ingestion into `ops.pipeline_events` in BigQuery.

## Operating Model

- Backfills are bounded by explicit start and end dates.
- Validation failures are routed to `dead_letter.jsonl` instead of silently dropped.
- The publish target is configuration-driven and no longer hard-coded in the pipeline.
- Operational events use a dedicated observability topic, separate from the scheduler orchestration topic.
- Runtime workspaces can be isolated in a temporary directory while still reusing the checked-in dbt project.

## Why The Layout Matters

The repository keeps a small surface area on purpose. Contributors can inspect the full workflow quickly, run it locally with `uv`, and map the same concepts to GCS, BigQuery, Pub/Sub, and Cloud Scheduler through Terraform.

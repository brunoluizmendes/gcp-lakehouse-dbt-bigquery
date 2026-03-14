# Architecture

        ## Objective

        Modern GCS + BigQuery lakehouse portfolio with layered dbt models, low-maintenance orchestration, and explicit ops telemetry.

        ## Design Notes

        - Implements raw, stage, and analytics layers with stable seeds, incremental-safe logic, and explicit business keys.
- Keeps orchestration-first operations simple by separating ingestion windows from transformation windows.
- Models an `ops` dataset mindset locally through run logs and event streams stored alongside artifacts.

        ## Local Data Flow

        1. Python ingestion writes raw JSONL artifacts to `artifacts/raw/`.
        2. Validation and reconciliation write clean CSVs to `dbt/runtime_seeds/`.
        3. dbt builds staging and analytics models on local DuckDB.
        4. Publish writes an auditable outbox plus published payloads.
        5. All steps emit `pipeline_runs`, `pipeline_events`, and `dead_letter` artifacts.

        ## Why This Matters

        The repository is intentionally small enough to review quickly while still exposing the operating model clients usually care about: reliable retries, clean reconciliation points, and a clear handover path to managed cloud services.

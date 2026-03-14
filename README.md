# GCP Lakehouse Implementation

        Modern GCS + BigQuery lakehouse portfolio with layered dbt models, low-maintenance orchestration, and explicit ops telemetry.

        This repository is built as a public consulting portfolio for Upwork and mirrors how a senior data engineer would package a production-facing SMB data ops engagement: small surface area, strong operating model, explicit data contracts, and observability that makes failures auditable.

        ## Outcome

        Demonstrates a low-cost GCP lakehouse that supports BI and activation workloads without sacrificing backfill safety, idempotency, or operator visibility.

        ## Buyer Focus

        SMB and mid-market teams moving from spreadsheets or brittle scripts into a governed BigQuery-centric analytics stack.

        ## Architecture Snapshot

        - Implements raw, stage, and analytics layers with stable seeds, incremental-safe logic, and explicit business keys.
- Keeps orchestration-first operations simple by separating ingestion windows from transformation windows.
- Models an `ops` dataset mindset locally through run logs and event streams stored alongside artifacts.

        ## Tech Stack

        - `Python 3.11`
- `dbt layered modeling`
- `DuckDB local execution path`
- `BigQuery-oriented architecture`
- `Cloud Scheduler / Cloud Build handoff model`
- `Structured operational event logging`
- `Terraform for GCP datasets and buckets`

        ## Core Entities

        - `raw_orders`
- `raw_billing`
- `raw_product_usage`

        ## Operational Controls

        - Deduplicates raw SaaS-style extracts before analytics marts are built.
- Uses event-time fallback logic to keep backfills and delayed updates deterministic.
- Tracks ingest, transform, and publish latency as structured events.

        ## Local Demo

        ```bash
        python -m venv .venv
        source .venv/bin/activate
        python -m pip install --upgrade pip
        python -m pip install -e '.[dev]'
        python -m gcp_lakehouse_demo demo
        ```

        The demo performs:

        1. synthetic ingestion into raw operational artifacts
        2. validation and reconciliation into `dbt/runtime_seeds`
        3. `dbt seed`, `dbt run`, and `dbt test` against local DuckDB
        4. publish/outbox generation with run and event logs

        ## Repository Layout

        - `src/gcp_lakehouse_demo`: pipeline code, config loading, logging, domain definitions
        - `dbt/`: runnable dbt project using local DuckDB for the demo workflow
        - `infra/terraform/`: minimal deployable baseline for `GCP`
        - `docs/`: architecture notes and operational runbooks
        - `tests/`: unit and smoke coverage for pipeline contracts

        ## Cloud Deployment Story

        The repo runs locally on DuckDB so hiring teams can test it immediately, while the Terraform baseline maps the same concepts to GCS, BigQuery, and Cloud Scheduler / Cloud Build.

        ## Runbooks Included

        - Add new API or SaaS extracts without breaking raw/stage contracts.
- Run bounded historical backfills while keeping warehouse costs visible.
- Use ops logs to isolate failing sources before re-running transformations.

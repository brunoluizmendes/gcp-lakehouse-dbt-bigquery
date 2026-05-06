# GCP Lakehouse Implementation

Modern GCS + BigQuery lakehouse portfolio with layered dbt models, low-maintenance orchestration, and explicit ops telemetry.

## Quickstart

The default developer workflow uses `uv` and Python 3.11+.

```bash
make setup
make doctor
```

If you do not already have Python 3.11 available locally, `uv` can provision it during `make setup`. A manual virtual environment is only a fallback:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

## Run The Demo

For local validation, use the Make target. It runs the pipeline with an explicit mock telemetry backend so the repo stays reproducible without GCP credentials:

```bash
make demo
```

For the real cloud path, configure Pub/Sub telemetry first and then run the CLI directly:

```bash
export TELEMETRY_GCP_PROJECT_ID=my-gcp-project
export TELEMETRY_PUBSUB_TOPIC=gcp-lakehouse-dev-events
uv run gcp-lakehouse-dbt-bigquery demo
```

Useful operational commands:

```bash
uv run gcp-lakehouse-dbt-bigquery show-config
uv run gcp-lakehouse-dbt-bigquery doctor
GCP_LAKEHOUSE_TELEMETRY_BACKEND=mock uv run gcp-lakehouse-dbt-bigquery demo
uv run gcp-lakehouse-dbt-bigquery backfill --start 2026-02-01 --end 2026-02-02
uv run gcp-lakehouse-dbt-bigquery clean-artifacts
```

Generated artifacts land in:

- `artifacts/raw`
- `artifacts/ops`
- `artifacts/published`
- `artifacts/warehouse/local.duckdb`
- `dbt/runtime_seeds`

## Validate Changes

`make check` is the official local validation path. It runs diagnostics, Ruff, pytest, the demo smoke flow, and Terraform formatting and validation. The Make targets use an explicit mock telemetry backend so CI and local validation do not depend on a live GCP project.

```bash
make check
```

Additional focused commands:

```bash
make fmt
make lint
make test
make dbt
```

## Project Layout

- `src/gcp_lakehouse_demo/`: pipeline code, CLI, config loading, and operational logging.
- `configs/`: runtime configuration defaults.
- `dbt/`: dbt project and local DuckDB profile.
- `infra/terraform/`: baseline GCS, BigQuery, Pub/Sub, Scheduler, and Pub/Sub-to-BigQuery event ingestion.
- `docs/`: architecture notes and runbooks.
- `tests/`: unit, CLI, config, and smoke coverage.

Further reading:

- [Architecture](docs/architecture.md)
- [Runbook](docs/runbook.md)
- [Terraform README](infra/terraform/README.md)

## Troubleshooting

- `uv sync` fails with Python 3.9:
  run `uv sync --python 3.11 --extra dev` explicitly.
- `demo` or `backfill` fails with a telemetry configuration error:
  either set `TELEMETRY_GCP_PROJECT_ID` and `TELEMETRY_PUBSUB_TOPIC`, or use the explicit mock override for local validation.
- `doctor` reports `dbt_module_available: false`:
  rerun `make setup` so `dbt-duckdb` is installed inside the managed environment.
- `doctor` reports `telemetry_ready: false`:
  confirm the telemetry env vars or rerun through `make doctor` for the mock-backed local workflow.
- `transform` or `demo` fails after partial cleanup:
  run `uv run gcp-lakehouse-dbt-bigquery clean-artifacts` and retry.
- Terraform validation fails before initialization:
  run `terraform -chdir=infra/terraform init -backend=false` once, then retry `make check`.

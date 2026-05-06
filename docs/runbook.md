# Runbook

## Standard Local Flow

```bash
make setup
make doctor
make demo
make check
```

## Day-2 Operations

- Inspect `artifacts/ops/pipeline_runs.jsonl` and `pipeline_events.jsonl` first.
- Query `ops.pipeline_events` in BigQuery when you need the cloud-side operational history.
- Review `dead_letter.jsonl` when validation or relation checks reject records.
- Use `show-config` to confirm the active warehouse path, publish target, telemetry topic, and config file.
- Prefer `backfill --start ... --end ...` over rerunning open-ended historical loads.

## Standard Recovery Flow

1. Run `uv run gcp-lakehouse-dbt-bigquery doctor`.
2. Confirm whether the failure is in ingest, validate, transform, or publish.
3. Inspect `artifacts/ops/dead_letter.jsonl` for rejected records and root-cause tags.
4. Check whether `telemetry_ready` is false because of missing Pub/Sub config or a missing mock override.
5. Clean generated state with `uv run gcp-lakehouse-dbt-bigquery clean-artifacts` if the workspace is inconsistent.
6. Re-run the affected command or a bounded `backfill` after the fix.
7. Finish with `make check` before closing the incident.

## dbt-Specific Checks

When debugging only the transformation layer, use:

```bash
make dbt
```

That regenerates the demo inputs, refreshes runtime seeds, and then runs the dbt project through the same interface used by the CLI with explicit mock telemetry for local validation.

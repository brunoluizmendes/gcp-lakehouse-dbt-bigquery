# Runbook

        ## Day-2 Operations

        - Add new API or SaaS extracts without breaking raw/stage contracts.
- Run bounded historical backfills while keeping warehouse costs visible.
- Use ops logs to isolate failing sources before re-running transformations.

        ## Standard Recovery Flow

        1. Inspect `artifacts/ops/pipeline_runs.jsonl` and `pipeline_events.jsonl`.
        2. Confirm whether failures are ingest, validation, dbt, or publish related.
        3. Review `dead_letter.jsonl` for the rejected records and root-cause tags.
        4. Re-run the affected command or a bounded `backfill` after applying the fix.
        5. Validate downstream row counts and publish targets before closing the incident.

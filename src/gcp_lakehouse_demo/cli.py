import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from .pipeline import PortfolioPipeline

DESCRIPTION = """
Local operator CLI for the GCP lakehouse demo.

The recommended contributor workflow is:
  1. uv sync --python 3.11 --extra dev
  2. make doctor
  3. make demo
  4. make check
""".strip()

EXAMPLES = """
Examples:
  uv run gcp-lakehouse-dbt-bigquery show-config
  uv run gcp-lakehouse-dbt-bigquery doctor
  TELEMETRY_GCP_PROJECT_ID=my-project \\
  TELEMETRY_PUBSUB_TOPIC=gcp-lakehouse-dev-events \\
  uv run gcp-lakehouse-dbt-bigquery demo
  GCP_LAKEHOUSE_TELEMETRY_BACKEND=mock uv run gcp-lakehouse-dbt-bigquery demo
  uv run gcp-lakehouse-dbt-bigquery backfill --start 2026-02-01 --end 2026-02-02
  uv run gcp-lakehouse-dbt-bigquery clean-artifacts
""".strip()


def _add_common_paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=None,
        help="Runtime workspace. Defaults to the repository root.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional YAML config path. Relative paths are resolved from the project root.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gcp-lakehouse-dbt-bigquery",
        description=DESCRIPTION,
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_common_paths(parser)
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")

    subparsers.add_parser(
        "show-config",
        help="Print the fully resolved configuration.",
        description="Inspect the resolved runtime configuration and the config file in use.",
    )
    subparsers.add_parser(
        "doctor",
        help="Run local environment diagnostics.",
        description=(
            "Check Python, dbt availability, telemetry readiness, "
            "config resolution, and runtime paths."
        ),
    )
    subparsers.add_parser(
        "clean-artifacts",
        help="Remove generated runtime artifacts.",
        description="Delete local artifacts, dbt targets, and generated runtime seeds.",
    )
    subparsers.add_parser(
        "demo",
        help="Run ingest, validate, transform, and publish end-to-end.",
        description="Execute the full local demo workflow against DuckDB and generated artifacts.",
    )
    subparsers.add_parser(
        "ingest",
        help="Generate synthetic raw extracts.",
        description="Write demo raw JSONL extracts into artifacts/raw.",
    )
    subparsers.add_parser(
        "validate",
        help="Validate raw extracts and materialize runtime seeds.",
        description="Apply deduplication, field validation, and reconciliation before dbt runs.",
    )
    subparsers.add_parser(
        "transform",
        help="Run dbt seed, run, and test.",
        description="Execute the dbt project using the local DuckDB profile.",
    )
    subparsers.add_parser(
        "publish",
        help="Write the outbox and published payloads.",
        description="Publish validated rows using the target declared in the runtime config.",
    )

    backfill = subparsers.add_parser(
        "backfill",
        help="Run a bounded ingest/validate/transform/publish window.",
        description="Execute a bounded backfill for the provided inclusive date range.",
    )
    backfill.add_argument("--start", required=True, help="Window start. Format: YYYY-MM-DD.")
    backfill.add_argument("--end", required=True, help="Window end. Format: YYYY-MM-DD.")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    pipeline = PortfolioPipeline(base_dir=args.base_dir, config_path=args.config)
    if args.command == "show-config":
        result = pipeline.show_config()
    elif args.command == "doctor":
        result = pipeline.doctor()
    elif args.command == "clean-artifacts":
        result = pipeline.clean_artifacts()
    elif args.command == "demo":
        result = pipeline.demo()
    elif args.command == "ingest":
        result = pipeline.ingest()
    elif args.command == "validate":
        result = pipeline.validate()
    elif args.command == "transform":
        result = pipeline.transform()
    elif args.command == "publish":
        result = pipeline.publish()
    else:
        result = pipeline.backfill(args.start, args.end)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

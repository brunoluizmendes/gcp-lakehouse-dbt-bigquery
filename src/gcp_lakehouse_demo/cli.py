import argparse
import json
from pathlib import Path

from .pipeline import PortfolioPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gcp-lakehouse-dbt-bigquery")
    parser.add_argument("--base-dir", type=Path, default=None)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("demo")
    subparsers.add_parser("ingest")
    subparsers.add_parser("validate")
    subparsers.add_parser("transform")
    subparsers.add_parser("publish")

    backfill = subparsers.add_parser("backfill")
    backfill.add_argument("--start", required=True)
    backfill.add_argument("--end", required=True)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    pipeline = PortfolioPipeline(base_dir=args.base_dir)
    if args.command == "demo":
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

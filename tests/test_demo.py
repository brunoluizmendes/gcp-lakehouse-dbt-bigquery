import json

from gcp_lakehouse_demo.pipeline import PortfolioPipeline
from gcp_lakehouse_demo.telemetry import MockEventPublisher


def test_demo_runs_end_to_end_in_temp_workspace(tmp_path):
    pipeline = PortfolioPipeline(base_dir=tmp_path, event_publisher=MockEventPublisher())

    result = pipeline.demo()

    assert result["publish"]["published"] > 0
    assert (tmp_path / "artifacts" / "raw").exists()
    assert (tmp_path / "artifacts" / "ops" / "pipeline_runs.jsonl").exists()
    assert (tmp_path / "artifacts" / "published" / "raw_orders.jsonl").exists()
    assert (tmp_path / "dbt" / "runtime_seeds" / "raw_orders.csv").exists()

    published_lines = (
        (tmp_path / "artifacts" / "published" / "raw_orders.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert all(json.loads(line)["target"] == "bigquery.analytics" for line in published_lines)

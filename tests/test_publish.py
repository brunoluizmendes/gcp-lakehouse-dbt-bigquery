import json

from gcp_lakehouse_demo.pipeline import PortfolioPipeline


def test_publish_creates_outbox_records(tmp_path):
    pipeline = PortfolioPipeline(base_dir=tmp_path)
    pipeline.ingest()
    pipeline.validate()
    result = pipeline.publish()

    assert result["published"] > 0
    outbox_path = tmp_path / "artifacts" / "ops" / "outbox.jsonl"
    entries = [json.loads(line) for line in outbox_path.read_text(encoding="utf-8").splitlines()]
    assert all(entry["target"] == "bigquery.analytics" for entry in entries)

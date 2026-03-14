import json

from gcp_lakehouse_demo.pipeline import PortfolioPipeline


def test_validate_routes_bad_records_to_dead_letter(tmp_path):
    pipeline = PortfolioPipeline(base_dir=tmp_path)
    pipeline.ingest()
    summary = pipeline.validate()

    assert summary["validated_records"] > 0
    dead_letter_path = tmp_path / "artifacts" / "ops" / "dead_letter.jsonl"
    assert dead_letter_path.exists()
    contents = dead_letter_path.read_text(encoding="utf-8").splitlines()
    entries = [json.loads(line) for line in contents]
    assert entries

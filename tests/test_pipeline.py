import json
import subprocess

import pytest

from gcp_lakehouse_demo.pipeline import PortfolioPipeline
from gcp_lakehouse_demo.telemetry import MockEventPublisher


def build_pipeline(tmp_path):
    publisher = MockEventPublisher()
    pipeline = PortfolioPipeline(base_dir=tmp_path, event_publisher=publisher)
    return pipeline, publisher


def test_validate_routes_bad_records_to_dead_letter(tmp_path):
    pipeline, _ = build_pipeline(tmp_path)
    pipeline.ingest()
    summary = pipeline.validate()

    assert summary["validated_records"] > 0
    dead_letter_path = tmp_path / "artifacts" / "ops" / "dead_letter.jsonl"
    assert dead_letter_path.exists()
    contents = dead_letter_path.read_text(encoding="utf-8").splitlines()
    entries = [json.loads(line) for line in contents]
    assert entries


def test_transform_surfaces_dbt_failures(monkeypatch, tmp_path):
    pipeline, _ = build_pipeline(tmp_path)
    pipeline.ingest()
    pipeline.validate()

    def fake_run(*args, **kwargs):
        raise subprocess.CalledProcessError(
            returncode=2,
            cmd=args[0],
            output="",
            stderr="broken model",
        )

    monkeypatch.setattr("gcp_lakehouse_demo.pipeline.subprocess.run", fake_run)

    with pytest.raises(RuntimeError, match="dbt command failed"):
        pipeline.transform()


def test_clean_artifacts_removes_generated_files(tmp_path):
    pipeline, _ = build_pipeline(tmp_path)
    pipeline.ingest()
    pipeline.validate()

    result = pipeline.clean_artifacts()

    assert str(tmp_path / "artifacts") in result["removed"]
    assert not (tmp_path / "artifacts").exists()
    assert (tmp_path / "dbt" / "runtime_seeds").exists()
    assert not list((tmp_path / "dbt" / "runtime_seeds").glob("*.csv"))


def test_runtime_commands_require_configured_cloud_telemetry(tmp_path):
    pipeline = PortfolioPipeline(base_dir=tmp_path)

    with pytest.raises(RuntimeError, match="Telemetry is incomplete"):
        pipeline.ingest()


def test_pipeline_publishes_operational_events_with_mock_publisher(tmp_path):
    pipeline, publisher = build_pipeline(tmp_path)

    pipeline.ingest()

    event_types = [event["event_type"] for event in publisher.published_events]

    assert "run_started" in event_types
    assert "ingest_completed" in event_types
    assert "run_finished" in event_types

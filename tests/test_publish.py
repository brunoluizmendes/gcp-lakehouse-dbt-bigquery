import json

from gcp_lakehouse_demo.pipeline import PortfolioPipeline
from gcp_lakehouse_demo.telemetry import MockEventPublisher


def test_publish_uses_configured_target(tmp_path):
    config_path = tmp_path / "custom.yml"
    config_path.write_text(
        "\n".join(
            [
                "pipeline_name: custom-pipeline",
                "publish:",
                "  target: custom.target",
                "telemetry:",
                "  enabled: true",
                "  gcp_project_id: test-project",
                "  pubsub_topic: custom-events",
            ]
        ),
        encoding="utf-8",
    )

    pipeline = PortfolioPipeline(
        base_dir=tmp_path,
        config_path=config_path,
        event_publisher=MockEventPublisher(),
    )
    pipeline.ingest()
    pipeline.validate()
    result = pipeline.publish()

    assert result["published"] > 0
    assert result["target"] == "custom.target"
    outbox_path = tmp_path / "artifacts" / "ops" / "outbox.jsonl"
    entries = [json.loads(line) for line in outbox_path.read_text(encoding="utf-8").splitlines()]
    assert all(entry["target"] == "custom.target" for entry in entries)

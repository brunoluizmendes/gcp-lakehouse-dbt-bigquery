import json

from gcp_lakehouse_demo.models import EventLog
from gcp_lakehouse_demo.telemetry import MockEventPublisher


def test_event_log_serializes_payload_to_json_string():
    event = EventLog.from_payload(
        run_id="run-123",
        pipeline_name="demo",
        environment="dev",
        event_type="run_started",
        entity="pipeline",
        status="started",
        payload={"command": "demo", "window_start": None},
    )

    assert json.loads(event.payload_json) == {"command": "demo", "window_start": None}


def test_mock_event_publisher_captures_events():
    publisher = MockEventPublisher()
    event = EventLog.from_payload(
        run_id="run-123",
        pipeline_name="demo",
        environment="dev",
        event_type="run_started",
        entity="pipeline",
        status="started",
        payload={"command": "demo"},
    )

    publisher.publish(event)

    assert publisher.published_events[0]["event_type"] == "run_started"

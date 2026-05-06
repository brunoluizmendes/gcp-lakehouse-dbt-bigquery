import json
import os
from pathlib import Path
from typing import Protocol

import structlog

from .models import EventLog
from .ops import append_jsonl

logger = structlog.get_logger()

DEFAULT_TELEMETRY_BACKEND = "pubsub"
MOCK_TELEMETRY_BACKEND = "mock"


class EventPublisher(Protocol):
    def publish(self, event: EventLog) -> None: ...


def resolve_telemetry_backend() -> str:
    return os.getenv("GCP_LAKEHOUSE_TELEMETRY_BACKEND", DEFAULT_TELEMETRY_BACKEND).strip()


class MockEventPublisher:
    def __init__(self) -> None:
        self.published_events: list[dict[str, object]] = []

    def publish(self, event: EventLog) -> None:
        self.published_events.append(event.model_dump(mode="json"))


class PubSubEventPublisher:
    def __init__(
        self,
        *,
        project_id: str,
        topic: str,
        client: object | None = None,
        timeout_seconds: float = 10.0,
    ) -> None:
        if client is None:
            from google.cloud import pubsub_v1

            client = pubsub_v1.PublisherClient()
        self.client = client
        self.timeout_seconds = timeout_seconds
        if topic.startswith("projects/"):
            self.topic_path = topic
        else:
            self.topic_path = self.client.topic_path(project_id, topic)

    def publish(self, event: EventLog) -> None:
        payload = json.dumps(event.model_dump(mode="json"), sort_keys=True).encode("utf-8")
        future = self.client.publish(self.topic_path, payload)
        future.result(timeout=self.timeout_seconds)


class EventTelemetry:
    def __init__(self, *, event_log_path: Path, publisher: EventPublisher) -> None:
        self.event_log_path = event_log_path
        self.publisher = publisher

    def emit(self, event: EventLog) -> None:
        payload = event.model_dump(mode="json")
        append_jsonl(self.event_log_path, [payload])
        logger.info("pipeline_event", **payload)
        self.publisher.publish(event)

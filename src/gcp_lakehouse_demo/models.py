import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class RetryPolicy(BaseModel):
    max_attempts: int = 3
    initial_delay_seconds: int = 10


class ScheduleConfig(BaseModel):
    cron: str = "0 * * * *"
    sla_minutes: int = 30


class PublishConfig(BaseModel):
    target: str = "bigquery.analytics"


class TelemetryConfig(BaseModel):
    enabled: bool = True
    gcp_project_id: str | None = None
    pubsub_topic: str | None = None


class AppConfig(BaseModel):
    pipeline_name: str = "portfolio-demo"
    environment: str = "dev"
    batch_size: int = 500
    warehouse_path: Path
    alert_email: str = "ops@example.com"
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    publish: PublishConfig = Field(default_factory=PublishConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)


class RunContext(BaseModel):
    run_id: str = Field(default_factory=lambda: f"run-{uuid4().hex[:12]}")
    pipeline_name: str
    command: str
    started_at: datetime = Field(default_factory=datetime.utcnow)
    environment: str = "dev"
    window_start: str | None = None
    window_end: str | None = None


class EventLog(BaseModel):
    event_id: str = Field(default_factory=lambda: f"evt-{uuid4().hex[:12]}")
    run_id: str
    pipeline_name: str
    environment: str
    event_type: str
    entity: str
    status: str
    attempt: int = 1
    duration_ms: int = 0
    payload_json: str = "{}"
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @classmethod
    def from_payload(
        cls,
        *,
        run_id: str,
        pipeline_name: str,
        environment: str,
        event_type: str,
        entity: str,
        status: str,
        payload: dict[str, Any] | None = None,
        attempt: int = 1,
        duration_ms: int = 0,
    ) -> "EventLog":
        return cls(
            run_id=run_id,
            pipeline_name=pipeline_name,
            environment=environment,
            event_type=event_type,
            entity=entity,
            status=status,
            attempt=attempt,
            duration_ms=duration_ms,
            payload_json=json.dumps(payload or {}, default=str, sort_keys=True),
        )


class DeadLetterRecord(BaseModel):
    run_id: str
    entity: str
    reason: str
    record: dict[str, Any]
    created_at: datetime = Field(default_factory=datetime.utcnow)


class OutboxRecord(BaseModel):
    run_id: str
    entity: str
    target: str
    idempotency_key: str
    payload: dict[str, Any]
    created_at: datetime = Field(default_factory=datetime.utcnow)

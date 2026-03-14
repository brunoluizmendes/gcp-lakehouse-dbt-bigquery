from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class RetryPolicy(BaseModel):
    max_attempts: int = 3
    initial_delay_seconds: int = 10


class RunContext(BaseModel):
    run_id: str = Field(default_factory=lambda: f"run-{uuid4().hex[:12]}")
    pipeline_name: str
    command: str
    started_at: datetime = Field(default_factory=datetime.utcnow)
    environment: str = "dev"
    window_start: str | None = None
    window_end: str | None = None


class EventLog(BaseModel):
    run_id: str
    pipeline_name: str
    event_type: str
    entity: str
    status: str
    attempt: int = 1
    duration_ms: int = 0
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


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

import csv
import json
from collections.abc import Iterable
from pathlib import Path

import structlog

from .models import DeadLetterRecord, EventLog

structlog.configure(processors=[structlog.processors.JSONRenderer(sort_keys=True)])
logger = structlog.get_logger()


def append_jsonl(path: Path, records: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, default=str, sort_keys=True) + "\n")


def write_jsonl(path: Path, records: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, default=str, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def emit_event(path: Path, event: EventLog) -> None:
    payload = event.model_dump(mode="json")
    append_jsonl(path, [payload])
    logger.info("pipeline_event", **payload)


def emit_dead_letter(path: Path, record: DeadLetterRecord) -> None:
    payload = record.model_dump(mode="json")
    append_jsonl(path, [payload])
    logger.warning("dead_letter", **payload)

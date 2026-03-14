import hashlib
import subprocess
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .definitions import ENTITY_RULES, PRIMARY_ENTITY, PUBLISH_TARGET, RELATION_CHECKS, SEED_DATA
from .models import DeadLetterRecord, EventLog, OutboxRecord, RunContext
from .ops import (
    append_jsonl,
    emit_dead_letter,
    emit_event,
    read_csv,
    read_jsonl,
    write_csv,
    write_jsonl,
)
from .settings import PROJECT_ROOT


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unsupported date format: {value}")


class PortfolioPipeline:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or PROJECT_ROOT
        self.config = load_config(self.base_dir)
        self.artifacts_dir = self.base_dir / "artifacts"
        self.warehouse_dir = self.artifacts_dir / "warehouse"
        self.ops_dir = self.artifacts_dir / "ops"
        self.raw_dir = self.artifacts_dir / "raw"
        self.publish_dir = self.artifacts_dir / "published"
        self.dbt_dir = self.base_dir / "dbt"
        self.runtime_seed_dir = self.dbt_dir / "runtime_seeds"
        self.run_log_path = self.ops_dir / "pipeline_runs.jsonl"
        self.event_log_path = self.ops_dir / "pipeline_events.jsonl"
        self.dead_letter_path = self.ops_dir / "dead_letter.jsonl"
        self.outbox_path = self.ops_dir / "outbox.jsonl"
        self.warehouse_dir.mkdir(parents=True, exist_ok=True)

    def _begin_run(
        self,
        command: str,
        window_start: str | None = None,
        window_end: str | None = None,
    ) -> RunContext:
        context = RunContext(
            pipeline_name=self.config["pipeline_name"],
            command=command,
            environment=self.config["environment"],
            window_start=window_start,
            window_end=window_end,
        )
        emit_event(
            self.event_log_path,
            EventLog(
                run_id=context.run_id,
                pipeline_name=context.pipeline_name,
                        event_type="run_started",
                        entity="pipeline",
                        status="started",
                        payload={
                            "command": command,
                            "window_start": window_start,
                            "window_end": window_end,
                        },
                    ),
                )
        return context

    def _finish_run(self, context: RunContext, status: str, summary: dict[str, Any]) -> None:
        append_jsonl(
            self.run_log_path,
            [
                {
                    **context.model_dump(mode="json"),
                    "finished_at": datetime.utcnow().isoformat(),
                    "status": status,
                    "summary": summary,
                }
            ],
        )
        emit_event(
            self.event_log_path,
            EventLog(
                run_id=context.run_id,
                pipeline_name=context.pipeline_name,
                event_type="run_finished",
                entity="pipeline",
                status=status,
                payload=summary,
            ),
        )

    def _window_filter(
        self,
        entity_name: str,
        rows: list[dict[str, Any]],
        window_start: str | None,
        window_end: str | None,
    ) -> list[dict[str, Any]]:
        date_field = ENTITY_RULES[entity_name]["date_field"]
        if not window_start and not window_end:
            return rows
        start_dt = parse_date(window_start) if window_start else None
        end_dt = parse_date(window_end) if window_end else None
        filtered = []
        for row in rows:
            raw_value = row.get(date_field)
            current = parse_date(str(raw_value)) if raw_value else None
            if current is None:
                continue
            if start_dt and current < start_dt:
                continue
            if end_dt and current > end_dt:
                continue
            filtered.append(row)
        return filtered

    def ingest(
        self,
        window_start: str | None = None,
        window_end: str | None = None,
    ) -> dict[str, int]:
        context = self._begin_run("ingest", window_start, window_end)
        counts: dict[str, int] = {}
        try:
            for entity_name, rows in SEED_DATA.items():
                current_rows = self._window_filter(entity_name, rows, window_start, window_end)
                write_jsonl(self.raw_dir / f"{entity_name}.jsonl", current_rows)
                counts[entity_name] = len(current_rows)
                emit_event(
                    self.event_log_path,
                    EventLog(
                        run_id=context.run_id,
                        pipeline_name=context.pipeline_name,
                        event_type="ingest_completed",
                        entity=entity_name,
                        status="success",
                        payload={"records": len(current_rows)},
                    ),
                )
            self._finish_run(context, "success", {"step": "ingest", "records": counts})
            return counts
        except Exception as exc:
            self._finish_run(context, "failed", {"step": "ingest", "error": str(exc)})
            raise

    def _validate_row(
        self,
        entity_name: str,
        row: dict[str, Any],
        seen: set[str],
        run_id: str,
    ) -> tuple[bool, list[str]]:
        rules = ENTITY_RULES[entity_name]
        errors: list[str] = []
        unique_field = rules["unique_field"]
        unique_value = str(row.get(unique_field, ""))
        if not unique_value:
            errors.append(f"missing_{unique_field}")
        elif unique_value in seen:
            errors.append("duplicate_record")
        required_fields = rules["required_fields"]
        for field_name in required_fields:
            if row.get(field_name) in ("", None):
                errors.append(f"missing_{field_name}")
        for field_name in rules["numeric_fields"]:
            try:
                if float(row[field_name]) < 0:
                    errors.append(f"negative_{field_name}")
            except (KeyError, TypeError, ValueError):
                errors.append(f"invalid_numeric_{field_name}")
        try:
            parse_date(str(row.get(rules["date_field"], "")))
        except ValueError:
            errors.append(f"invalid_date_{rules['date_field']}")
        if errors:
            emit_dead_letter(
                self.dead_letter_path,
                DeadLetterRecord(
                    run_id=run_id,
                    entity=entity_name,
                    reason=";".join(errors),
                    record=row,
                ),
            )
            return False, errors
        seen.add(unique_value)
        return True, []

    def validate(self) -> dict[str, int]:
        context = self._begin_run("validate")
        summary = {"validated_records": 0, "dead_letters": 0}
        try:
            for entity_name in SEED_DATA:
                rows = read_jsonl(self.raw_dir / f"{entity_name}.jsonl")
                seen: set[str] = set()
                clean_rows: list[dict[str, Any]] = []
                for row in rows:
                    is_valid, errors = self._validate_row(entity_name, row, seen, context.run_id)
                    if is_valid:
                        clean_rows.append(row)
                        summary["validated_records"] += 1
                    else:
                        summary["dead_letters"] += 1
                        emit_event(
                            self.event_log_path,
                            EventLog(
                                run_id=context.run_id,
                                pipeline_name=context.pipeline_name,
                                event_type="validation_rejected",
                                entity=entity_name,
                                status="warning",
                                payload={"errors": errors, "record": row},
                            ),
                        )
                write_csv(self.runtime_seed_dir / f"{entity_name}.csv", clean_rows)
                emit_event(
                    self.event_log_path,
                    EventLog(
                        run_id=context.run_id,
                        pipeline_name=context.pipeline_name,
                        event_type="validation_completed",
                        entity=entity_name,
                        status="success",
                        payload={"validated_records": len(clean_rows)},
                    ),
                )
            relation_issues = self._run_relation_checks(context.run_id)
            summary["dead_letters"] += relation_issues
            self._finish_run(context, "success", summary)
            return summary
        except Exception as exc:
            self._finish_run(context, "failed", {"step": "validate", "error": str(exc)})
            raise

    def _run_relation_checks(self, run_id: str) -> int:
        issues = 0
        for check in RELATION_CHECKS:
            left_rows = read_csv(self.runtime_seed_dir / f"{check['left_entity']}.csv")
            right_rows = read_csv(self.runtime_seed_dir / f"{check['right_entity']}.csv")
            left_agg: defaultdict[str, float] = defaultdict(float)
            right_agg: defaultdict[str, float] = defaultdict(float)
            for row in left_rows:
                left_agg[row[check["key"]]] += float(row[check["left_metric"]])
            for row in right_rows:
                right_agg[row[check["key"]]] += float(row[check["right_metric"]])
            for business_key, left_value in left_agg.items():
                right_value = right_agg.get(business_key, 0.0)
                mode = check.get("mode", "equal")
                tolerance = float(check.get("tolerance", 0.01))
                if mode == "equal" and abs(left_value - right_value) > tolerance:
                    issues += 1
                    emit_dead_letter(
                        self.dead_letter_path,
                        DeadLetterRecord(
                            run_id=run_id,
                            entity=check["left_entity"],
                            reason=f"relation_mismatch:{left_value}!={right_value}",
                            record={"business_key": business_key, "check": check},
                        ),
                    )
                if mode == "less_or_equal" and left_value > right_value + tolerance:
                    issues += 1
                    emit_dead_letter(
                        self.dead_letter_path,
                        DeadLetterRecord(
                            run_id=run_id,
                            entity=check["left_entity"],
                            reason=f"relation_overage:{left_value}>{right_value}",
                            record={"business_key": business_key, "check": check},
                        ),
                    )
        return issues

    def transform(self) -> dict[str, str]:
        context = self._begin_run("transform")
        commands = [
            ["dbt", "--no-use-colors", "seed", "--profiles-dir", "."],
            ["dbt", "--no-use-colors", "run", "--profiles-dir", "."],
            ["dbt", "--no-use-colors", "test", "--profiles-dir", "."],
        ]
        try:
            output_lines = []
            for command in commands:
                started = time.perf_counter()
                result = subprocess.run(
                    command,
                    cwd=self.dbt_dir,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                duration_ms = int((time.perf_counter() - started) * 1000)
                output_lines.append(result.stdout)
                emit_event(
                    self.event_log_path,
                    EventLog(
                        run_id=context.run_id,
                        pipeline_name=context.pipeline_name,
                        event_type="dbt_command_completed",
                        entity="dbt",
                        status="success",
                        duration_ms=duration_ms,
                        payload={"command": " ".join(command)},
                    ),
                )
            summary = {"status": "success", "commands": len(commands)}
            self._finish_run(context, "success", summary)
            return {"stdout": "\n".join(output_lines)}
        except Exception as exc:
            self._finish_run(context, "failed", {"step": "transform", "error": str(exc)})
            raise

    def publish(self) -> dict[str, int]:
        context = self._begin_run("publish")
        source_rows = read_csv(self.runtime_seed_dir / f"{PRIMARY_ENTITY}.csv")
        published = 0
        try:
            records = []
            for row in source_rows:
                natural_key = str(row[ENTITY_RULES[PRIMARY_ENTITY]["unique_field"]])
                idempotency_key = hashlib.sha256(
                    f"{PRIMARY_ENTITY}:{natural_key}:{PUBLISH_TARGET}".encode()
                ).hexdigest()
                payload = OutboxRecord(
                    run_id=context.run_id,
                    entity=PRIMARY_ENTITY,
                    target=PUBLISH_TARGET,
                    idempotency_key=idempotency_key,
                    payload=row,
                )
                records.append(payload.model_dump(mode="json"))
                published += 1
            append_jsonl(self.outbox_path, records)
            write_jsonl(self.publish_dir / f"{PRIMARY_ENTITY}.jsonl", records)
            emit_event(
                self.event_log_path,
                EventLog(
                    run_id=context.run_id,
                    pipeline_name=context.pipeline_name,
                    event_type="publish_completed",
                    entity=PRIMARY_ENTITY,
                    status="success",
                    payload={"published": published, "target": PUBLISH_TARGET},
                ),
            )
            self._finish_run(context, "success", {"published": published})
            return {"published": published}
        except Exception as exc:
            self._finish_run(context, "failed", {"step": "publish", "error": str(exc)})
            raise

    def demo(self) -> dict[str, Any]:
        result = {
            "ingest": self.ingest(),
            "validate": self.validate(),
            "transform": self.transform(),
            "publish": self.publish(),
        }
        return result

    def backfill(self, window_start: str, window_end: str) -> dict[str, Any]:
        self.ingest(window_start=window_start, window_end=window_end)
        self.validate()
        self.transform()
        return self.publish()

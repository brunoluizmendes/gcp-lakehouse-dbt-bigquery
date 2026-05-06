import hashlib
import importlib.util
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config, resolve_config_path
from .definitions import ENTITY_RULES, PRIMARY_ENTITY, RELATION_CHECKS, SEED_DATA
from .models import DeadLetterRecord, EventLog, OutboxRecord, RunContext
from .ops import append_jsonl, emit_dead_letter, read_csv, read_jsonl, write_csv, write_jsonl
from .settings import PROJECT_ROOT
from .telemetry import (
    DEFAULT_TELEMETRY_BACKEND,
    MOCK_TELEMETRY_BACKEND,
    EventPublisher,
    EventTelemetry,
    MockEventPublisher,
    PubSubEventPublisher,
    resolve_telemetry_backend,
)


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
    def __init__(
        self,
        base_dir: Path | None = None,
        project_dir: Path | None = None,
        config_path: Path | None = None,
        event_publisher: EventPublisher | None = None,
        telemetry_backend: str | None = None,
    ) -> None:
        self.project_dir = project_dir or PROJECT_ROOT
        self.base_dir = base_dir or self.project_dir
        self.config_path = resolve_config_path(self.project_dir, config_path)
        self.config = load_config(
            base_dir=self.base_dir,
            project_dir=self.project_dir,
            config_path=config_path,
        )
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
        self.telemetry_backend = telemetry_backend or (
            MOCK_TELEMETRY_BACKEND if event_publisher is not None else resolve_telemetry_backend()
        )
        self._prepare_runtime_workspace()
        self.warehouse_dir.mkdir(parents=True, exist_ok=True)
        self.event_telemetry = EventTelemetry(
            event_log_path=self.event_log_path,
            publisher=self._build_event_publisher(event_publisher),
        )

    def _prepare_runtime_workspace(self) -> None:
        source_dbt_dir = self.project_dir / "dbt"
        if self.base_dir != self.project_dir and source_dbt_dir.exists():
            shutil.copytree(
                source_dbt_dir,
                self.dbt_dir,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("runtime_seeds", "target", "logs", "dbt_packages"),
            )
        self.dbt_dir.mkdir(parents=True, exist_ok=True)
        self.runtime_seed_dir.mkdir(parents=True, exist_ok=True)

    def _telemetry_config_complete(self) -> bool:
        telemetry = self.config.telemetry
        return bool(telemetry.gcp_project_id and telemetry.pubsub_topic)

    def _build_event_publisher(
        self,
        event_publisher: EventPublisher | None,
    ) -> EventPublisher:
        if event_publisher is not None:
            return event_publisher
        if self.telemetry_backend == MOCK_TELEMETRY_BACKEND:
            return MockEventPublisher()
        if self.telemetry_backend != DEFAULT_TELEMETRY_BACKEND:
            return MockEventPublisher()
        if not self.config.telemetry.enabled or not self._telemetry_config_complete():
            return MockEventPublisher()
        return PubSubEventPublisher(
            project_id=self.config.telemetry.gcp_project_id or "",
            topic=self.config.telemetry.pubsub_topic or "",
        )

    def _require_telemetry_ready(self) -> None:
        if self.telemetry_backend == MOCK_TELEMETRY_BACKEND:
            return
        if self.telemetry_backend != DEFAULT_TELEMETRY_BACKEND:
            raise RuntimeError(f"Unsupported telemetry backend: {self.telemetry_backend}")
        if not self.config.telemetry.enabled:
            raise RuntimeError(
                "Telemetry is disabled. Runtime commands require telemetry.enabled=true "
                "or the explicit mock backend override."
            )
        if not self._telemetry_config_complete():
            raise RuntimeError(
                "Telemetry is incomplete. Set TELEMETRY_GCP_PROJECT_ID and "
                "TELEMETRY_PUBSUB_TOPIC or use the mock backend for local validation."
            )
        if importlib.util.find_spec("google.cloud.pubsub_v1") is None:
            raise RuntimeError(
                "google-cloud-pubsub is not available. "
                "Run make setup before executing runtime commands."
            )

    def _event(
        self,
        *,
        run_id: str,
        event_type: str,
        entity: str,
        status: str,
        payload: dict[str, Any] | None = None,
        duration_ms: int = 0,
        attempt: int = 1,
    ) -> EventLog:
        return EventLog.from_payload(
            run_id=run_id,
            pipeline_name=self.config.pipeline_name,
            environment=self.config.environment,
            event_type=event_type,
            entity=entity,
            status=status,
            payload=payload,
            duration_ms=duration_ms,
            attempt=attempt,
        )

    def _emit_event(self, event: EventLog) -> None:
        self._require_telemetry_ready()
        self.event_telemetry.emit(event)

    def _begin_run(
        self,
        command: str,
        window_start: str | None = None,
        window_end: str | None = None,
    ) -> RunContext:
        context = RunContext(
            pipeline_name=self.config.pipeline_name,
            command=command,
            environment=self.config.environment,
            window_start=window_start,
            window_end=window_end,
        )
        self._emit_event(
            self._event(
                run_id=context.run_id,
                event_type="run_started",
                entity="pipeline",
                status="started",
                payload={
                    "command": command,
                    "window_start": window_start,
                    "window_end": window_end,
                },
            )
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
        self._emit_event(
            self._event(
                run_id=context.run_id,
                event_type="run_finished",
                entity="pipeline",
                status=status,
                payload=summary,
            )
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
                self._emit_event(
                    self._event(
                        run_id=context.run_id,
                        event_type="ingest_completed",
                        entity=entity_name,
                        status="success",
                        payload={"records": len(current_rows)},
                    )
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
                        self._emit_event(
                            self._event(
                                run_id=context.run_id,
                                event_type="validation_rejected",
                                entity=entity_name,
                                status="warning",
                                payload={"errors": errors, "record": row},
                            )
                        )
                write_csv(self.runtime_seed_dir / f"{entity_name}.csv", clean_rows)
                self._emit_event(
                    self._event(
                        run_id=context.run_id,
                        event_type="validation_completed",
                        entity=entity_name,
                        status="success",
                        payload={"validated_records": len(clean_rows)},
                    )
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

    def _dbt_command(self, *args: str) -> list[str]:
        return [
            sys.executable,
            "-m",
            "dbt.cli.main",
            "--no-use-colors",
            *args,
            "--profiles-dir",
            ".",
        ]

    def transform(self) -> dict[str, str]:
        context = self._begin_run("transform")
        commands = [
            self._dbt_command("seed"),
            self._dbt_command("run"),
            self._dbt_command("test"),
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
                output_lines.append(result.stdout.strip())
                self._emit_event(
                    self._event(
                        run_id=context.run_id,
                        event_type="dbt_command_completed",
                        entity="dbt",
                        status="success",
                        duration_ms=duration_ms,
                        payload={"command": " ".join(command)},
                    )
                )
            summary = {"status": "success", "commands": len(commands)}
            self._finish_run(context, "success", summary)
            return {"stdout": "\n\n".join(line for line in output_lines if line)}
        except subprocess.CalledProcessError as exc:
            stdout = (exc.stdout or "").strip()
            stderr = (exc.stderr or "").strip()
            summary = {
                "step": "transform",
                "command": " ".join(exc.cmd),
                "stdout": stdout,
                "stderr": stderr,
                "returncode": exc.returncode,
            }
            self._finish_run(context, "failed", summary)
            raise RuntimeError(
                f"dbt command failed ({exc.returncode}): {' '.join(exc.cmd)}\n{stderr}"
            ) from exc

    def publish(self) -> dict[str, int | str]:
        context = self._begin_run("publish")
        source_rows = read_csv(self.runtime_seed_dir / f"{PRIMARY_ENTITY}.csv")
        published = 0
        target = self.config.publish.target
        try:
            records = []
            for row in source_rows:
                natural_key = str(row[ENTITY_RULES[PRIMARY_ENTITY]["unique_field"]])
                idempotency_key = hashlib.sha256(
                    f"{PRIMARY_ENTITY}:{natural_key}:{target}".encode()
                ).hexdigest()
                payload = OutboxRecord(
                    run_id=context.run_id,
                    entity=PRIMARY_ENTITY,
                    target=target,
                    idempotency_key=idempotency_key,
                    payload=row,
                )
                records.append(payload.model_dump(mode="json"))
                published += 1
            append_jsonl(self.outbox_path, records)
            write_jsonl(self.publish_dir / f"{PRIMARY_ENTITY}.jsonl", records)
            self._emit_event(
                self._event(
                    run_id=context.run_id,
                    event_type="publish_completed",
                    entity=PRIMARY_ENTITY,
                    status="success",
                    payload={"published": published, "target": target},
                )
            )
            self._finish_run(context, "success", {"published": published, "target": target})
            return {"published": published, "target": target}
        except Exception as exc:
            self._finish_run(context, "failed", {"step": "publish", "error": str(exc)})
            raise

    def show_config(self) -> dict[str, Any]:
        return {
            "base_dir": str(self.base_dir),
            "project_dir": str(self.project_dir),
            "config_path": str(self.config_path) if self.config_path else None,
            "telemetry_backend": self.telemetry_backend,
            "config": self.config.model_dump(mode="json"),
        }

    def doctor(self) -> dict[str, Any]:
        python_version = ".".join(str(part) for part in sys.version_info[:3])
        pubsub_module_available = importlib.util.find_spec("google.cloud.pubsub_v1") is not None
        telemetry_ready = self.telemetry_backend == MOCK_TELEMETRY_BACKEND or (
            self.telemetry_backend == DEFAULT_TELEMETRY_BACKEND
            and self.config.telemetry.enabled
            and self._telemetry_config_complete()
            and pubsub_module_available
        )
        checks = {
            "python_supported": sys.version_info >= (3, 11),
            "dbt_module_available": importlib.util.find_spec("dbt") is not None,
            "dbt_project_exists": self.dbt_dir.exists(),
            "runtime_seed_dir_exists": self.runtime_seed_dir.exists(),
            "warehouse_parent_exists": self.config.warehouse_path.parent.exists(),
            "config_file_found": self.config_path.exists() if self.config_path else False,
            "telemetry_backend_supported": self.telemetry_backend
            in {DEFAULT_TELEMETRY_BACKEND, MOCK_TELEMETRY_BACKEND},
            "telemetry_enabled": self.config.telemetry.enabled,
            "telemetry_config_complete": self._telemetry_config_complete(),
            "telemetry_pubsub_module_available": pubsub_module_available,
            "telemetry_ready": telemetry_ready,
        }
        status_checks = dict(checks)
        if self.telemetry_backend == MOCK_TELEMETRY_BACKEND:
            status_checks["telemetry_config_complete"] = True
            status_checks["telemetry_enabled"] = True
        status = "ok" if all(status_checks.values()) else "warning"
        return {
            "status": status,
            "python_version": python_version,
            "base_dir": str(self.base_dir),
            "project_dir": str(self.project_dir),
            "config_path": str(self.config_path) if self.config_path else None,
            "warehouse_path": str(self.config.warehouse_path),
            "publish_target": self.config.publish.target,
            "telemetry_backend": self.telemetry_backend,
            "telemetry_gcp_project_id": self.config.telemetry.gcp_project_id,
            "telemetry_pubsub_topic": self.config.telemetry.pubsub_topic,
            "checks": checks,
        }

    def clean_artifacts(self) -> dict[str, list[str]]:
        removed: list[str] = []
        skipped: list[str] = []
        targets = [
            self.artifacts_dir,
            self.runtime_seed_dir,
            self.dbt_dir / "logs",
            self.dbt_dir / "target",
        ]
        for target in targets:
            if target.is_dir():
                shutil.rmtree(target)
                removed.append(str(target))
            elif target.exists():
                target.unlink()
                removed.append(str(target))
            else:
                skipped.append(str(target))
        self.runtime_seed_dir.mkdir(parents=True, exist_ok=True)
        return {"removed": removed, "skipped": skipped}

    def demo(self) -> dict[str, Any]:
        return {
            "ingest": self.ingest(),
            "validate": self.validate(),
            "transform": self.transform(),
            "publish": self.publish(),
        }

    def backfill(self, window_start: str, window_end: str) -> dict[str, Any]:
        self.ingest(window_start=window_start, window_end=window_end)
        self.validate()
        self.transform()
        return self.publish()

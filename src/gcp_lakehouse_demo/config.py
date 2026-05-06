import os
from pathlib import Path
from typing import Any

import yaml

from .models import AppConfig
from .settings import DEFAULT_CONFIG_PATH, DEFAULT_CONFIG_RELATIVE_PATH

DEFAULT_CONFIG: dict[str, Any] = {
    "pipeline_name": "portfolio-demo",
    "environment": "dev",
    "batch_size": 500,
    "warehouse_path": "artifacts/warehouse/local.duckdb",
    "alert_email": "ops@example.com",
    "retry_policy": {"max_attempts": 3, "initial_delay_seconds": 10},
    "schedule": {"cron": "0 * * * *", "sla_minutes": 30},
    "publish": {"target": "bigquery.analytics"},
    "telemetry": {
        "enabled": True,
        "gcp_project_id": None,
        "pubsub_topic": None,
    },
}


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Unsupported boolean value: {value}")


def resolve_config_path(project_dir: Path, config_path: Path | None = None) -> Path | None:
    if config_path is not None:
        candidate = config_path if config_path.is_absolute() else (project_dir / config_path)
        return candidate
    env_config = os.getenv("GCP_LAKEHOUSE_CONFIG")
    if env_config:
        candidate = Path(env_config)
        return candidate if candidate.is_absolute() else (project_dir / candidate)
    project_default = project_dir / DEFAULT_CONFIG_RELATIVE_PATH
    if project_default.exists():
        return project_default
    return DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.exists() else None


def load_config(
    base_dir: Path,
    project_dir: Path,
    config_path: Path | None = None,
) -> AppConfig:
    resolved_config_path = resolve_config_path(project_dir, config_path)
    config = dict(DEFAULT_CONFIG)
    if resolved_config_path:
        loaded = yaml.safe_load(resolved_config_path.read_text(encoding="utf-8")) or {}
        config.update(loaded)
    if os.getenv("PIPELINE_NAME"):
        config["pipeline_name"] = os.environ["PIPELINE_NAME"]
    if os.getenv("ENVIRONMENT"):
        config["environment"] = os.environ["ENVIRONMENT"]
    if os.getenv("ALERT_EMAIL"):
        config["alert_email"] = os.environ["ALERT_EMAIL"]
    if os.getenv("BATCH_SIZE"):
        config["batch_size"] = int(os.environ["BATCH_SIZE"])
    if os.getenv("WAREHOUSE_PATH"):
        config["warehouse_path"] = os.environ["WAREHOUSE_PATH"]
    if os.getenv("PUBLISH_TARGET"):
        config.setdefault("publish", {})
        config["publish"]["target"] = os.environ["PUBLISH_TARGET"]
    if os.getenv("SCHEDULE_CRON"):
        config.setdefault("schedule", {})
        config["schedule"]["cron"] = os.environ["SCHEDULE_CRON"]
    if os.getenv("SCHEDULE_SLA_MINUTES"):
        config.setdefault("schedule", {})
        config["schedule"]["sla_minutes"] = int(os.environ["SCHEDULE_SLA_MINUTES"])
    if os.getenv("TELEMETRY_ENABLED"):
        config.setdefault("telemetry", {})
        config["telemetry"]["enabled"] = _parse_bool(os.environ["TELEMETRY_ENABLED"])
    if os.getenv("TELEMETRY_GCP_PROJECT_ID"):
        config.setdefault("telemetry", {})
        config["telemetry"]["gcp_project_id"] = os.environ["TELEMETRY_GCP_PROJECT_ID"]
    if os.getenv("TELEMETRY_PUBSUB_TOPIC"):
        config.setdefault("telemetry", {})
        config["telemetry"]["pubsub_topic"] = os.environ["TELEMETRY_PUBSUB_TOPIC"]
    warehouse_path = Path(config["warehouse_path"])
    if not warehouse_path.is_absolute():
        config["warehouse_path"] = base_dir / warehouse_path
    return AppConfig.model_validate(config)

import os
from pathlib import Path
from typing import Any

import yaml

from .models import RetryPolicy
from .settings import DEFAULT_CONFIG_PATH

DEFAULT_CONFIG: dict[str, Any] = {
    "pipeline_name": "portfolio-demo",
    "environment": "dev",
    "batch_size": 500,
    "warehouse_path": "artifacts/warehouse/local.duckdb",
    "alert_email": "ops@example.com",
    "retry_policy": {"max_attempts": 3, "initial_delay_seconds": 10},
    "schedule": {"cron": "0 * * * *", "sla_minutes": 30},
    "publish": {"target": "warehouse-sync"},
}


def load_config(base_dir: Path) -> dict[str, Any]:
    config_path = DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.exists() else None
    config = dict(DEFAULT_CONFIG)
    if config_path:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        config.update(loaded)
    if os.getenv("ENVIRONMENT"):
        config["environment"] = os.environ["ENVIRONMENT"]
    if os.getenv("ALERT_EMAIL"):
        config["alert_email"] = os.environ["ALERT_EMAIL"]
    if os.getenv("BATCH_SIZE"):
        config["batch_size"] = int(os.environ["BATCH_SIZE"])
    config["warehouse_path"] = str(base_dir / config["warehouse_path"])
    config["retry_policy"] = RetryPolicy(**config["retry_policy"]).model_dump()
    return config

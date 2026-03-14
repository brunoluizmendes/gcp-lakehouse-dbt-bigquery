from pathlib import Path

APP_NAME = "gcp-lakehouse-dbt-bigquery"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "dev.yml"

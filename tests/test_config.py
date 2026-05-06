from pathlib import Path

from gcp_lakehouse_demo.config import load_config, resolve_config_path


def test_load_config_resolves_runtime_paths_and_env_overrides(monkeypatch, tmp_path):
    project_dir = tmp_path / "project"
    base_dir = tmp_path / "runtime"
    config_dir = project_dir / "configs"
    config_dir.mkdir(parents=True)
    (config_dir / "dev.yml").write_text(
        "\n".join(
            [
                "pipeline_name: from-file",
                "warehouse_path: data/local.duckdb",
                "publish:",
                "  target: file.target",
                "telemetry:",
                "  enabled: true",
                "  gcp_project_id: file-project",
                "  pubsub_topic: file-topic",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PUBLISH_TARGET", "env.target")
    monkeypatch.setenv("TELEMETRY_GCP_PROJECT_ID", "env-project")
    monkeypatch.setenv("TELEMETRY_PUBSUB_TOPIC", "env-topic")

    config = load_config(base_dir=base_dir, project_dir=project_dir)

    assert config.pipeline_name == "from-file"
    assert config.publish.target == "env.target"
    assert config.warehouse_path == base_dir / "data" / "local.duckdb"
    assert config.telemetry.gcp_project_id == "env-project"
    assert config.telemetry.pubsub_topic == "env-topic"


def test_resolve_config_path_prefers_explicit_path(tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    explicit = Path("configs/custom.yml")

    resolved = resolve_config_path(project_dir, explicit)

    assert resolved == project_dir / explicit

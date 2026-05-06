import json

from gcp_lakehouse_demo.cli import build_parser, main


def test_cli_help_describes_contributor_workflow():
    help_text = build_parser().format_help()

    assert "uv sync --python 3.11 --extra dev" in help_text
    assert "show-config" in help_text
    assert "clean-artifacts" in help_text


def test_cli_show_config_prints_json(capsys, tmp_path):
    main(["--base-dir", str(tmp_path), "show-config"])

    payload = json.loads(capsys.readouterr().out)

    assert payload["base_dir"] == str(tmp_path)
    assert "config" in payload


def test_cli_doctor_prints_health_checks(capsys, tmp_path):
    main(["--base-dir", str(tmp_path), "doctor"])

    payload = json.loads(capsys.readouterr().out)

    assert payload["status"] in {"ok", "warning"}
    assert "python_supported" in payload["checks"]

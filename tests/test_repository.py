import importlib.util
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_clean_source_directory_is_accepted(tmp_path):
    (tmp_path / "README.md").write_text("A source-only application.")
    (tmp_path / ".env.example").write_text("BOOKBRIDGE_MODEL_API_KEY=\n")
    report = load_script("check_repository").inspect(tmp_path)
    assert report["result"] == "passed" and report["files"] == 2


@pytest.mark.parametrize("name", ["models/config.json", ".venv/lib/package.py", "runtime/data/books.sqlite3", ".env", "weights.safetensors", "model.gguf", "cached.whl"])
def test_repository_rejects_model_and_local_files(tmp_path, name):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("fixture")
    report = load_script("check_repository").inspect(tmp_path)
    assert report["result"] == "failed" and report["issues"][0]["file"] == name


def test_repository_checks_index_even_for_forced_ignored_files(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("models/\n")
    (tmp_path / "models").mkdir()
    (tmp_path / "models/weights.safetensors").write_text("not real weights")
    subprocess.run(["git", "add", "-f", "models/weights.safetensors"], cwd=tmp_path, check=True)
    report = load_script("check_repository").inspect(tmp_path, staged=True)
    assert report["result"] == "failed" and report["files"] == 1


def test_repository_rejects_accidental_credentials(tmp_path):
    (tmp_path / "settings.txt").write_text("token=" + "sk-" + "a" * 30)
    assert load_script("check_repository").inspect(tmp_path)["result"] == "failed"


def test_service_environment_is_literal_and_preserves_overrides(tmp_path, monkeypatch):
    manager = load_script("manage_services")
    path = tmp_path / ".env"
    path.write_text("BOOKBRIDGE_TEST_PATH='models/a b' # comment\nBOOKBRIDGE_TEST_VALUE=$(literal)\nBOOKBRIDGE_TEST_PORT=9999\n")
    monkeypatch.delenv("BOOKBRIDGE_TEST_PATH", raising=False)
    monkeypatch.delenv("BOOKBRIDGE_TEST_VALUE", raising=False)
    monkeypatch.setenv("BOOKBRIDGE_TEST_PORT", "7777")
    manager.load_environment(path)
    import os
    assert os.environ["BOOKBRIDGE_TEST_PATH"] == "models/a b"
    assert os.environ["BOOKBRIDGE_TEST_VALUE"] == "$(literal)"
    assert os.environ["BOOKBRIDGE_TEST_PORT"] == "7777"
    os.environ.pop("BOOKBRIDGE_TEST_PATH")
    os.environ.pop("BOOKBRIDGE_TEST_VALUE")


def test_model_service_resolves_project_relative_paths(tmp_path, monkeypatch):
    manager = load_script("manage_services")
    monkeypatch.setattr(manager, "ROOT", tmp_path)
    python = tmp_path / ".venv-model/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()
    (tmp_path / "models/Qwen3-4B").mkdir(parents=True)
    monkeypatch.delenv("BOOKBRIDGE_MODEL_PYTHON", raising=False)
    monkeypatch.delenv("BOOKBRIDGE_MODEL_PATH", raising=False)
    command, _ = manager.command_for("model")
    assert command[0] == str(python)
    assert command[command.index("--model") + 1] == str(tmp_path / "models/Qwen3-4B")


def test_machine_metadata_is_rejected_and_anonymized(tmp_path):
    import xml.etree.ElementTree as ET
    address = '.'.join(['203', '0', '113', '7'])
    home = '/home' + '/example-person/workspace'
    element = ET.Element('testsuite', {'hostname': 'example-machine', 'tests': '56', 'failures': '0'})
    raw = ET.tostring(element) + ('\n' + address + '\n' + home).encode()
    checker = load_script('check_repository')
    assert len(checker.privacy_issues(raw)) == 3
    sanitized = load_script('anonymize_report').anonymize(raw)
    assert not checker.privacy_issues(sanitized)
    assert b'tests="56"' in sanitized and b'failures="0"' in sanitized
    assert address.encode() not in sanitized and home.encode() not in sanitized
    import json
    metadata = json.dumps(dict(host_name='example-machine')).encode()
    assert checker.privacy_issues(metadata)
    assert not checker.privacy_issues(load_script('anonymize_report').anonymize(metadata))


def test_loopback_and_anonymous_host_are_allowed():
    import xml.etree.ElementTree as ET
    raw = ET.tostring(ET.Element('testsuite', {'hostname': 'test-host'})) + b' http://127.0.0.1:18088'
    assert not load_script('check_repository').privacy_issues(raw)

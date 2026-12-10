"""Own-process lifecycle only. Never stops an existing model service."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime/processes"
LOGS = ROOT / "runtime/logs"


def load_environment(path=None):
    """Read simple KEY=value settings without executing shell expressions."""
    path = Path(path) if path else ROOT / ".env"
    if not path.exists():
        return
    for number, original in enumerate(path.read_text().splitlines(), 1):
        line = original.strip()
        if not line or line.startswith("#"):
            continue
        line = line.removeprefix("export ")
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise SystemExit(f"Invalid environment setting on line {number} of {path.name}")
        value = value.strip()
        if value.startswith(("'", '"')):
            parts = shlex.split(value, comments=True)
            if len(parts) != 1:
                raise SystemExit(f"Invalid quoted value on line {number} of {path.name}")
            value = parts[0]
        else:
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


def project_path(value):
    path = Path(value).expanduser()
    return path if path.is_absolute() else ROOT / path


def command_for(service):
    if service == "app":
        port = os.environ.get("BOOKBRIDGE_PORT", "18088")
        url = f"http://127.0.0.1:{port}/api/health"
        command = [sys.executable, "-m", "uvicorn", "bookbridge.app:create_app", "--factory", "--app-dir", str(ROOT), "--host", os.environ.get("BOOKBRIDGE_HOST", "127.0.0.1"), "--port", port, "--workers", "1"]
    else:
        port = os.environ.get("BOOKBRIDGE_MODEL_PORT", "18080")
        url = f"http://127.0.0.1:{port}/v1/models"
        python = project_path(os.environ.get("BOOKBRIDGE_MODEL_PYTHON", ".venv-model/bin/python"))
        model_path = project_path(os.environ.get("BOOKBRIDGE_MODEL_PATH", "models/Qwen3-4B"))
        if not python.is_file() or not model_path.is_dir():
            raise SystemExit("Model environment or weights are missing. Follow the model setup section in README.md, or set the existing paths in .env.")
        command = [str(python), "-m", "vllm.entrypoints.openai.api_server", "--model", str(model_path), "--host", "127.0.0.1", "--port", port, "--served-model-name", os.environ.get("BOOKBRIDGE_MODEL", "gaac-qwen3-4b"), "--tensor-parallel-size", "1", "--dtype", "bfloat16", "--max-model-len", os.environ.get("BOOKBRIDGE_CONTEXT_WINDOW", "4096"), "--max-num-seqs", "4", "--gpu-memory-utilization", "0.60", "--enforce-eager", "--generation-config", "vllm", "--enable-prefix-caching"]
    return command, url


def identity(pid):
    result = subprocess.run(["ps", "-p", str(pid), "-o", "lstart=", "-o", "args="], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def url_ready(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("service", choices=["app", "model"])
    parser.add_argument("action", choices=["run", "start", "stop", "status"])
    args = parser.parse_args()
    load_environment()
    if args.action == "run":
        command, _ = command_for(args.service)
        os.chdir(ROOT)
        os.execvpe(command[0], command, os.environ)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with (RUNTIME / "services.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state_path = RUNTIME / f"{args.service}.json"
        state = json.loads(state_path.read_text()) if state_path.exists() else None
        owned = bool(state and identity(state["pid"]) == state["identity"])
        if args.action == "status":
            print(json.dumps({"service":args.service,"owned_running":owned,"pid":state["pid"] if owned else None},ensure_ascii=False))
            return
        if args.action == "stop":
            if not owned:
                print("No matching owned process; nothing stopped.")
                return
            os.killpg(state["pid"], signal.SIGTERM)
            for _ in range(100):
                if identity(state["pid"]) != state["identity"]:
                    state_path.unlink(missing_ok=True)
                    print("Owned service stopped.")
                    return
                time.sleep(0.1)
            raise SystemExit("Service is still shutting down; inspect logs. No forced kill was sent.")
        if owned:
            print(f"Already running: PID {state['pid']}")
            return
        command, url = command_for(args.service)
        if url_ready(url):
            print("Endpoint already responds; reuse it after checking model identity. No process created or adopted.")
            return
        LOGS.mkdir(parents=True, exist_ok=True)
        log_path = LOGS / f"{args.service}.log"
        with log_path.open("ab") as log:
            process = subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        time.sleep(0.25)
        if process.poll() is not None:
            raise SystemExit(f"Service exited; inspect {log_path}")
        state_path.write_text(json.dumps({"pid":process.pid,"identity":identity(process.pid),"command":command,"health_url":url},indent=2))
        print(f"Started owned {args.service}: PID {process.pid}. Logs: {log_path}. Health: {url}")


if __name__ == "__main__":
    main()

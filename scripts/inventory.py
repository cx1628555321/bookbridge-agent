"""Read-only environment inventory; never prints environment variables or keys."""
import importlib.metadata
import json
import platform
import subprocess
import sys


packages = {}
for name in ["fastapi","uvicorn","httpx","langgraph","tenacity","torch","transformers","vllm","sglang"]:
    try: packages[name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: packages[name] = None
try:
    gpu = subprocess.run(["nvidia-smi","--query-gpu=name,memory.total,memory.used,driver_version","--format=csv,noheader"],capture_output=True,text=True,timeout=10)
    gpu_info = gpu.stdout.strip() if gpu.returncode == 0 else "unavailable"
except (OSError,subprocess.TimeoutExpired): gpu_info = "unavailable"
print(json.dumps({"python":sys.version,"platform":platform.platform(),"packages":packages,"gpu":gpu_info},ensure_ascii=False,indent=2))

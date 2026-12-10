"""Check the exact staged source or an extracted source directory before sharing."""
import argparse
from datetime import datetime, timezone
import json
import ipaddress
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {"models", "checkpoints", "runtime", ".runtime", "data", "logs", ".cache", "venv", "env", "__pycache__", ".pytest_cache", "build", "dist"}
WEIGHT_SUFFIXES = {".safetensors", ".gguf", ".bin", ".pt", ".pth", ".ckpt", ".onnx", ".engine", ".pkl", ".pickle", ".npz", ".npy", ".h5", ".hdf5", ".tflite", ".whl", ".db", ".sqlite", ".sqlite3", ".log", ".pyc", ".zip", ".gz"}
MAX_FILE_BYTES = 1024 * 1024
PRIVATE_KEY = re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----")
API_SECRET = re.compile(rb"\bsk-[A-Za-z0-9_-]{24,}")


def privacy_issues(content):
    reasons = []
    if re.search(rb"/(?:Users|home)/[A-Za-z0-9_.-]+(?:/|\b)", content):
        reasons.append("personal home or deployment path")
    hosts = re.findall(rb"hostname=[\x22\x27]([^\x22\x27]+)", content)
    hosts += re.findall(rb'"(?:hostname|host_name)"\s*:\s*"([^"\n]+)"', content)
    for host in hosts:
        if host not in {b"test-host", b"localhost", b"anonymous"}:
            reasons.append("identifying test hostname")
    for raw in re.findall(rb"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", content):
        try:
            address = ipaddress.ip_address(raw.decode())
        except ValueError:
            continue
        if not address.is_loopback and not address.is_unspecified:
            reasons.append("non-loopback server address")
    if re.search(rb'"(?:model_pid|pid)"\s*:\s*\d+', content):
        reasons.append("machine process identifier")
    return sorted(set(reasons))


def staged_files(root):
    listing = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=root)
    for entry in listing.split(b"\x00"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, oid, stage = metadata.decode().split()
        name = raw_path.decode()
        size = int(subprocess.check_output(["git", "cat-file", "-s", oid], cwd=root))
        yield name, size, lambda oid=oid: subprocess.check_output(["git", "cat-file", "blob", oid], cwd=root), mode == "120000" or stage != "0"


def directory_files(root):
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if path.is_symlink():
            yield relative.as_posix(), 0, lambda: b"", True
        elif path.is_file():
            yield relative.as_posix(), path.stat().st_size, path.read_bytes, False


def inspect(root, staged=False):
    issues, count, total = [], 0, 0
    files = staged_files(root) if staged else directory_files(root)
    for name, size, read, unsafe in files:
        count += 1
        total += size
        parts = PurePosixPath(name).parts
        if unsafe:
            issues.append({"file": name, "reason": "symlink or unresolved merge entry"})
        if any(part in EXCLUDED_DIRS or part.startswith(".venv") or part.endswith(".egg-info") for part in parts):
            issues.append({"file": name, "reason": "local environment, runtime data, or model directory"})
        path = PurePosixPath(name)
        if path.name.startswith(".env") and path.name != ".env.example":
            issues.append({"file": name, "reason": "private environment configuration"})
        if path.suffix.lower() in WEIGHT_SUFFIXES or size > MAX_FILE_BYTES:
            issues.append({"file": name, "reason": "weight, binary archive, runtime file, or file larger than 1 MiB"})
        if size <= MAX_FILE_BYTES and path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            content = read()
            if PRIVATE_KEY.search(content) or API_SECRET.search(content):
                issues.append({"file": name, "reason": "possible private key or API credential"})
            for reason in privacy_issues(content):
                issues.append({"file": name, "reason": reason})
    if not count:
        issues.append({"file": "", "reason": "no files to inspect"})
    return {"at": datetime.now(timezone.utc).isoformat(), "scope": "git index" if staged else "source directory", "result": "failed" if issues else "passed", "files": count, "bytes": total, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="inspect the exact Git index, including forced ignored files")
    parser.add_argument("--directory", type=Path, default=ROOT, help="source checkout or extracted source directory")
    parser.add_argument("--out", type=Path, help="optional JSON record; normally inside ignored runtime/reports")
    args = parser.parse_args()
    report = inspect(args.directory.resolve(), staged=args.staged)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["result"] == "passed" else 1)


if __name__ == "__main__":
    main()

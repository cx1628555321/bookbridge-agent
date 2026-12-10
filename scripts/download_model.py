"""Download the optional model outside the tracked source tree."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "Qwen/Qwen3-4B"


def main():
    parser = argparse.ArgumentParser(description="Download Qwen3-4B into ignored models/Qwen3-4B.")
    parser.add_argument("--revision", default="main", help="Hugging Face revision; resolved to a commit before download")
    parser.add_argument("--output", type=Path, default=ROOT / "models/Qwen3-4B")
    args = parser.parse_args()
    try:
        from huggingface_hub import HfApi, snapshot_download
    except ImportError:
        raise SystemExit("Install requirements/download.txt in the Python environment used for this command.")
    revision = HfApi().model_info(MODEL, revision=args.revision).sha
    output = args.output.expanduser().resolve()
    snapshot_download(repo_id=MODEL, revision=revision, local_dir=output)
    report = ROOT / "runtime/reports/model-download.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"model": MODEL, "revision": revision, "directory": str(output)}, indent=2) + "\n")
    print(f"Downloaded {MODEL} at {revision} to {output}")
    print(f"Download record: {report}")


if __name__ == "__main__":
    main()

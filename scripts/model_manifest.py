"""Record exact local model bytes; partial download metadata is not a revision pin."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--model-dir",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    entries=[]
    for path in sorted(args.model_dir.iterdir()):
        if not path.is_file():continue
        digest=hashlib.sha256()
        with path.open("rb") as file:
            for block in iter(lambda:file.read(8*1024*1024),b""):digest.update(block)
        entries.append({"file":path.name,"bytes":path.stat().st_size,"sha256":digest.hexdigest()})
    revisions={}
    for path in (args.model_dir/".cache/huggingface/download").glob("*.metadata"):
        lines=path.read_text().splitlines()
        if lines:revisions[path.name.removesuffix(".metadata")]=lines[0]
    result={"at":datetime.now(timezone.utc).isoformat(),"model":"Qwen/Qwen3-4B","directory_name":args.model_dir.name,"files":entries,"download_metadata_revisions":revisions,"revision_status":"partial metadata only; SHA-256 of each file is the authoritative local baseline"}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({"files":len(entries),"bytes":sum(e["bytes"] for e in entries),"manifest":str(args.out)}))


if __name__=="__main__":main()

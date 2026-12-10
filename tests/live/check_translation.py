"""Real endpoint check. Records native artifacts; does not score translation quality."""
import argparse
import json
from pathlib import Path
import time
from datetime import datetime, timezone

import httpx


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base-url",default="http://127.0.0.1:18088")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with httpx.Client(base_url=args.base_url,timeout=15,trust_env=False) as client:
        health=client.get("/api/health").json()
        (args.out/"health.json").write_text(json.dumps(health,ensure_ascii=False,indent=2))
        if not health["model"]["ready"]:
            raise SystemExit("Real model is not ready; no translation trial was performed.")
        text=(Path(__file__).resolve().parents[2]/"examples/chinese_book.txt").read_text()
        dispatched=datetime.now(timezone.utc).isoformat()
        response=client.post("/api/jobs",json={"title":"星河：真实模型功能试跑","text":text,"chunk_chars":400,"glossary":{"林舟":"Lin Zhou","青石镇":"Qingshi Town","星河号":"Star River"}})
        response.raise_for_status();job_id=response.json()["id"]
        start=time.monotonic()
        while time.monotonic()-start<1800:
            job=client.get(f"/api/jobs/{job_id}").json()
            print(job["status"],job["done"],"/",job["total"],flush=True)
            if job["status"] in ("completed","completed_with_warnings","failed","cancelled"):
                break
            time.sleep(3)
        for kind in ["json","bilingual","txt","calls"]:
            r=client.get(f"/api/jobs/{job_id}/export",params={"format":kind});r.raise_for_status()
            suffix={"json":"json","bilingual":"md","txt":"txt","calls":"jsonl"}[kind]
            (args.out/f"{kind}.{suffix}").write_text(r.text)
        report={"kind":"real_model_functional_trial","dispatched_at":dispatched,"job_id":job_id,"elapsed_seconds":time.monotonic()-start,"status":job["status"],"done":job["done"],"total":job["total"],"warnings":job["warnings"],"usage":job["usage"],"translation_quality":"pending_human_review","scope":"single job, sequential chunks, no benchmark or GAAC score"}
        (args.out/"summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        if job["done"]!=job["total"]:raise SystemExit("Trial incomplete; inspect saved artifacts.")


if __name__=="__main__":main()

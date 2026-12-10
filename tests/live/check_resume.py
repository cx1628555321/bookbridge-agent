"""Real model, repeated self-authored workload, managed-service restart verification."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shlex
import subprocess
import time

import httpx


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-url",default="http://127.0.0.1:18088")
    parser.add_argument("--ssh-host",required=True)
    parser.add_argument("--remote-dir",required=True)
    parser.add_argument("--repetitions",type=int,default=12)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    assert 1<=args.repetitions<=30
    sample=(Path(__file__).resolve().parents[2]/"examples/chinese_book.txt").read_text()
    chapter=0
    def heading(match):
        nonlocal chapter
        chapter+=1
        return f"第{chapter}章"
    text=re.sub(r"第[一二三]章",heading,"\n\n".join([sample]*args.repetitions))
    checks=[];started=time.monotonic();dispatch=datetime.now(timezone.utc).isoformat()
    with httpx.Client(base_url=args.base_url,timeout=15,trust_env=False) as client:
        health=client.get("/api/health").json()
        assert health["model"]["ready"]
        r=client.post("/api/jobs",json={"title":f"长文恢复验证 · 自编样章重复{args.repetitions}轮","text":text,"chunk_chars":400,"glossary":{"林舟":"Lin Zhou","青石镇":"Qingshi Town","星河号":"Star River"}})
        r.raise_for_status();job_id=r.json()["id"]
        for _ in range(200):
            job=client.get(f"/api/jobs/{job_id}").json()
            events=client.get(f"/api/jobs/{job_id}/events").json()["events"]
            if job["status"]=="running" and any(e["kind"]=="translating" for e in events):break
            time.sleep(.2)
        else:raise RuntimeError("Job did not start")
        client.post(f"/api/jobs/{job_id}/pause").raise_for_status()
        for _ in range(300):
            job=client.get(f"/api/jobs/{job_id}").json()
            if job["status"]=="paused":break
            time.sleep(.5)
        assert job["status"]=="paused" and job["done"]>=1,job
        before=client.get(f"/api/jobs/{job_id}/export",params={"format":"json"}).json()
        completed_indices={c["idx"] for c in before["chunks"] if c["status"] in ("done","needs_review")}
        prior_counts=Counter(c["chunk_idx"] for c in before["calls"])
        checks.append("real inference pause commits current chunk before stopping")
        (args.out/"before-restart.json").write_text(json.dumps(before,ensure_ascii=False,indent=2))
        for action in ["stop","start"]:
            command=f"cd {shlex.quote(args.remote_dir)} && .venv/bin/python scripts/manage_services.py app {action}"
            subprocess.run(["ssh","-o","BatchMode=yes","-o","ClearAllForwardings=yes",args.ssh_host,command],check=True,capture_output=True,text=True,timeout=30)
        for _ in range(100):
            try:
                if client.get("/api/health").status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.2)
        job=client.get(f"/api/jobs/{job_id}").json()
        assert job["status"]=="paused" and job["done"]==before["job"]["done"]
        checks.append("real remote service stop/start retains paused job and committed progress")
        client.post(f"/api/jobs/{job_id}/resume").raise_for_status()
        deadline=time.monotonic()+1800
        while time.monotonic()<deadline:
            job=client.get(f"/api/jobs/{job_id}").json()
            print(job["status"],job["done"],"/",job["total"],flush=True)
            if job["status"] in ("completed","completed_with_warnings","failed","cancelled"):break
            time.sleep(5)
        final=client.get(f"/api/jobs/{job_id}/export",params={"format":"json"}).json()
        for format,suffix in [("json","json"),("bilingual","md"),("txt","txt"),("calls","jsonl")]:
            response=client.get(f"/api/jobs/{job_id}/export",params={"format":format});response.raise_for_status()
            (args.out/f"{format}.{suffix}").write_text(response.text)
        assert job["done"]==job["total"],job
        assert "".join(c["source"] for c in final["chunks"])==text
        checks.append("all source characters covered exactly by persisted chunks")
        final_counts=Counter(c["chunk_idx"] for c in final["calls"])
        assert all(final_counts[i]==prior_counts[i] for i in completed_indices)
        checks.append("resume does not regenerate previously committed chunks")
        assert all(c["status"]=="ok" and c["prompt_tokens"] is not None and c["completion_tokens"] is not None for c in final["calls"])
        checks.append("every generation attempt retains native model usage")
        summary={"kind":"real_model_synthetic_long_workload","at":dispatch,"source":"self-authored sample repeated; not a natural full-book quality test","source_chars":len(text),"repetitions":args.repetitions,"concurrency":1,"job_id":job_id,"done":job["done"],"total":job["total"],"status":job["status"],"warnings":job["warnings"],"usage":job["usage"],"elapsed_seconds":round(time.monotonic()-started,3),"checks":checks,"translation_quality":"pending_human_review","performance_claim":"none; elapsed includes pause and restart"}
        (args.out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
        print(json.dumps(summary,ensure_ascii=False))


if __name__=="__main__":main()

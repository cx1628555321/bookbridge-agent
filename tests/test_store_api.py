import json

import pytest
from fastapi.testclient import TestClient

from bookbridge.app import create_app
from bookbridge.schemas import JobCreate
from conftest import FakeModel


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings, model_factory=FakeModel, start_worker=False)) as client:
        yield client


def create(client, **kw):
    response = client.post("/api/jobs", json={"text":"第一章 星河\n\n2026年，林舟出发。", **kw})
    assert response.status_code == 201
    return response.json()


def test_job_api_full_lifecycle(client):
    job = create(client, title="星河")
    store = client.app.state.store
    job_id = job["id"]
    assert client.get("/api/jobs").json()["jobs"][0]["title"] == "星河"
    assert client.get(f"/api/jobs/{job_id}/chunks/0").json()["source"].startswith("第一章")
    assert client.post(f"/api/jobs/{job_id}/pause").json()["status"] == "paused"
    store.save_chunk(job_id, 0, "In 2026, Lin Zhou set out.", [{"message":"check", "severity":"warning"}], 1)
    assert client.patch(f"/api/jobs/{job_id}/chunks/0", json={"translation":"In 2026, Lin Zhou set out."}).status_code == 200
    assert store.chunk(job_id, 0)["edited"] == 1
    assert client.post(f"/api/jobs/{job_id}/resume").json()["status"] == "queued"
    assert client.delete(f"/api/jobs/{job_id}").status_code == 409
    assert client.post(f"/api/jobs/{job_id}/cancel").json()["status"] == "cancelled"
    for format in ["txt", "bilingual", "json", "calls"]:
        response = client.get(f"/api/jobs/{job_id}/export?format={format}")
        assert response.status_code == 200 and "attachment" in response.headers["content-disposition"]
    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert client.get(f"/api/jobs/{job_id}").status_code == 404


def test_partial_export_marks_gaps_and_excludes_failed_candidate(client):
    job = create(client)
    response = client.get(f"/api/jobs/{job['id']}/export?format=txt")
    assert "部分译稿" in response.text and "partial" in response.headers["content-disposition"]
    store = client.app.state.store
    store.save_chunk(job["id"], 0, "TRUNCATED-CANDIDATE", [{"severity":"error", "message":"truncated"}], 2)
    with store.connect() as db:
        db.execute("UPDATE chunks SET status='failed' WHERE job_id=?", (job["id"],))
    assert "TRUNCATED-CANDIDATE" not in client.get(f"/api/jobs/{job['id']}/export").text
    assert "TRUNCATED-CANDIDATE" not in client.get(f"/api/jobs/{job['id']}/export?format=bilingual").text


@pytest.mark.parametrize("encoding", ["utf-8-sig", "gb18030"])
def test_upload_txt(client, encoding):
    response = client.post("/api/uploads", files={"file":("中文.txt", "中文电子书内容".encode(encoding),"text/plain")}, data={"target":"en", "glossary":json.dumps({"内容":"content"}, ensure_ascii=False)})
    assert response.status_code == 201
    assert response.json()["title"] == "中文" and response.json()["source_chars"] == 7


@pytest.mark.parametrize("filename,content", [("book.pdf", b"pdf"),("book.txt", b"\x00\x01"),("book.txt", b"")])
def test_reject_bad_uploads(client, filename, content):
    assert client.post("/api/uploads", files={"file":(filename,content)}).status_code == 422


def test_validation_and_origins(client):
    assert client.post("/api/jobs",json={"text":"  "}).status_code == 422
    assert client.post("/api/jobs",json={"text":"甲","target":"fr"}).status_code == 422
    assert client.post("/api/jobs",json={"text":"甲"},headers={"Origin":"https://attacker.example"}).status_code == 403
    assert client.post("/api/jobs",json={"text":"甲"},headers={"Origin":"http://testserver"}).status_code == 201
    assert client.post("/api/jobs",content=b"x",headers={"Content-Length":str(9*1024*1024)}).status_code == 413


def test_recovery_and_unknown_usage(store):
    job_id = store.create(JobCreate(text="故事"))
    store.update_job(job_id, status="running")
    call_id = store.start_call(job_id, 0, "translate", "test")
    store.recover()
    assert store.get(job_id)["status"] == "paused"
    assert store.calls(job_id)[0]["status"] == "interrupted"
    assert store.calls(job_id)[0]["completion_tokens"] is None
    assert store.get(job_id)["usage"]["unknown_usage_calls"] == 1
    store.finish_call(call_id, 10, usage={"prompt_tokens":12,"completion_tokens":3}, finish_reason="stop")
    assert store.get(job_id)["usage"]["completion_tokens"] == 3
    assert store.get(job_id)["usage"]["unknown_usage_calls"] == 0


def test_warning_edit_resolves_state(client):
    job = create(client)
    store = client.app.state.store
    store.save_chunk(job["id"],0,"Hello.",[{"severity":"warning","message":"check"}],2)
    store.update_job(job["id"],status="completed_with_warnings")
    assert client.patch(f"/api/jobs/{job['id']}/chunks/0",json={"translation":"Checked translation."}).status_code == 200
    assert store.get(job["id"])["status"] == "completed"


def test_events_and_security_headers(client):
    job = create(client, title="<script>alert(1)</script>")
    events=client.get(f"/api/jobs/{job['id']}/events").json()["events"]
    assert events and not client.get(f"/api/jobs/{job['id']}/events?after={events[-1]['id']}").json()["events"]
    response=client.get("/")
    assert response.status_code == 200 and "script-src 'self'" in response.headers["content-security-policy"]
    assert client.get("/api/health").json()["model"]["ready"]
    assert client.get("/api/jobs/nonexistent").status_code == 404
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 404


async def test_chunked_body_size_limit(settings):
    import httpx
    app = create_app(settings, model_factory=FakeModel, start_worker=False)
    async def oversized_body():
        for _ in range(10):
            yield b"x" * (1024 * 1024)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver") as client:
        response = await client.post("/api/jobs",content=oversized_body(),headers={"Content-Type":"application/json"})
        assert response.status_code == 413


def test_archive_restore_preserves_translation_and_usage(client):
    job = create(client, title="可归档的译稿")
    job_id = job["id"]
    store = client.app.state.store
    assert client.post(f"/api/jobs/{job_id}/archive").status_code == 409
    client.post(f"/api/jobs/{job_id}/pause")
    store.save_chunk(job_id, 0, "A preserved translation.", [], 1)
    call = store.start_call(job_id, 0, "translate", "test")
    store.finish_call(call, 12, usage={"prompt_tokens": 20, "completion_tokens": 7}, finish_reason="stop")
    before = store.get(job_id)["usage"]
    assert client.post(f"/api/jobs/{job_id}/archive").json()["archived"] == 1
    assert not client.get("/api/jobs").json()["jobs"]
    assert client.get("/api/jobs?archived=true").json()["jobs"][0]["id"] == job_id
    assert store.chunk(job_id, 0)["translation"] == "A preserved translation."
    assert store.get(job_id)["usage"] == before
    assert client.post(f"/api/jobs/{job_id}/restore").json()["archived"] == 0
    assert client.get("/api/jobs").json()["jobs"][0]["id"] == job_id
    assert not client.get("/api/jobs?archived=true").json()["jobs"]


def test_resuming_archived_job_restores_its_visibility(client):
    job = create(client)
    job_id = job["id"]
    client.post(f"/api/jobs/{job_id}/pause")
    client.post(f"/api/jobs/{job_id}/archive")
    resumed = client.post(f"/api/jobs/{job_id}/resume").json()
    assert resumed["status"] == "queued" and resumed["archived"] == 0
    assert client.get("/api/jobs").json()["jobs"][0]["id"] == job_id


def test_existing_database_gets_archive_flag_without_data_loss(settings, store):
    from bookbridge.store import Store
    job_id = store.create(JobCreate(text="迁移前的原文"))
    store.save_chunk(job_id, 0, "Existing translation.", [], 1)
    with store.connect() as db:
        db.execute("ALTER TABLE jobs DROP COLUMN archived")
    migrated = Store(settings.data_dir)
    assert migrated.get(job_id)["archived"] == 0
    assert migrated.chunk(job_id, 0)["source"] == "迁移前的原文"
    assert migrated.chunk(job_id, 0)["translation"] == "Existing translation."
    assert migrated.list_jobs()[0]["id"] == job_id

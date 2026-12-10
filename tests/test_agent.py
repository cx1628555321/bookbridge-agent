import asyncio

import pytest

from bookbridge.agent import build_graph
from bookbridge.quality import inspect_translation
from bookbridge.schemas import JobCreate
from bookbridge.worker import Worker
from conftest import FakeModel


async def test_bounded_repair_and_glossary():
    model = FakeModel(responses=[{"translation":"Zhou left.", "finish_reason":"stop"}, {"translation":"Lin Zhou left in 2026.", "finish_reason":"stop"}])
    state = await build_graph(model).ainvoke({"job":{"id":"test", "target":"en", "glossary":{"林舟":"Lin Zhou"}}, "chunk":{"idx":0,"source":"2026年，林舟出发。"}, "previous":"Earlier context."})
    assert state["attempts"] == 2 and not state["issues"]
    assert model.invocations[1]["feedback"]
    assert model.invocations[0]["previous"] == "Earlier context."


async def test_repairs_never_loop():
    model = FakeModel(responses=[{"translation":"", "finish_reason":"length"}]*2)
    state = await build_graph(model).ainvoke({"job":{"id":"test","target":"en","glossary":{}},"chunk":{"idx":0,"source":"原文"}})
    assert state["attempts"] == 2 and len(model.invocations) == 2
    assert state["issues"][0]["severity"] == "error"


@pytest.mark.parametrize("translation,finish,code", [("", "stop", "empty"), ("Hello", "length", "unfinished"), ("中文原文", "stop", "copied_source"), ("<think>hi", "stop", "reasoning_leak")])
def test_hard_quality_gates(translation, finish, code):
    assert any(i["code"] == code and i["severity"] == "error" for i in inspect_translation("中文原文", translation, "en", {}, finish))


async def test_worker_saves_and_resumes_without_repeating(settings, store):
    job_id = store.create(JobCreate(text="第一章 初见\n\n故事。\n第二章 重逢\n\n故事。"))
    store.save_chunk(job_id, 0, "An earlier translation.", [], 1)
    store.update_job(job_id, status="running")
    model = FakeModel()
    await Worker(settings, store, model).process(job_id)
    job = store.get(job_id)
    assert job["done"] == job["total"] and job["status"] == "completed"
    assert [i["idx"] for i in model.invocations] == [1]
    assert model.invocations[0]["previous"] == "An earlier translation."


async def test_worker_failure_retains_completed_chunks(settings, store):
    job_id = store.create(JobCreate(text="第一章 初见\n故事。\n第二章 重逢\n故事。"))
    model = FakeModel(responses=[{"translation":"Chapter One. The story begins.","finish_reason":"stop"}, ValueError("model offline")])
    await Worker(settings, store, model).process(job_id)
    assert store.get(job_id)["status"] == "failed"
    assert store.chunk(job_id, 0)["status"] == "done"
    assert store.chunk(job_id, 1)["status"] == "pending"
    store.control(job_id, "resume")
    await Worker(settings, store, FakeModel()).process(job_id)
    assert store.get(job_id)["done"] == 2


async def test_hard_failure_not_counted_as_complete(settings, store):
    job_id = store.create(JobCreate(text="中文原文"))
    model = FakeModel(responses=[{"translation":"中文原文","finish_reason":"stop"}]*2)
    await Worker(settings, store, model).process(job_id)
    assert store.get(job_id)["status"] == "failed" and store.get(job_id)["done"] == 0
    assert store.chunk(job_id, 0)["translation"] == "中文原文"
    assert store.chunk(job_id, 0)["status"] == "failed"


async def test_pause_and_cancel_at_boundaries(settings, store):
    for action, status in [("pause", "paused"), ("cancel", "cancelled")]:
        job_id = store.create(JobCreate(text="第一章 起航\n故事。\n第二章 回家\n故事。"))
        store.update_job(job_id, status="running")
        class Controlled(FakeModel):
            async def translate(self, *args, **kwargs):
                store.control(job_id, action)
                return await super().translate(*args, **kwargs)
        model = Controlled()
        await Worker(settings, store, model).process(job_id)
        assert store.get(job_id)["status"] == status
        assert store.get(job_id)["done"] == 1
        assert len(model.invocations) == 1


async def test_graceful_shutdown_retains_progress(settings, store):
    job_id = store.create(JobCreate(text="故事"))
    store.update_job(job_id, status="running")
    entered = asyncio.Event()
    class CancelModel(FakeModel):
        async def translate(self, *args, **kwargs):
            entered.set()
            await asyncio.Event().wait()
    task = asyncio.create_task(Worker(settings, store, CancelModel()).process(job_id))
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert store.get(job_id)["status"] == "paused"


async def test_worker_singleton_lock(settings, store):
    a, b = Worker(settings, store, FakeModel()), Worker(settings, store, FakeModel())
    a.start()
    try:
        with pytest.raises(RuntimeError):
            b.start()
    finally:
        await a.stop()

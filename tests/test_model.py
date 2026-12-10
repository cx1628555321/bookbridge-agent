import json

import httpx
import pytest

from bookbridge.model import ModelClient, TransientModelError
from bookbridge.schemas import JobCreate


def job_and_chunk(store):
    job_id=store.create(JobCreate(text="2026年，林舟起航。",glossary={"林舟":"Lin Zhou"}))
    return store.get(job_id), store.chunk(job_id,0)


async def test_native_usage_payload_and_retry(settings,store):
    attempts=[]
    async def endpoint(request):
        if request.url.path.endswith("tokenize"):
            return httpx.Response(200,json={"count":200})
        body=json.loads(request.content);attempts.append(body)
        if len(attempts)==1:
            return httpx.Response(503,json={"error":"busy"})
        return httpx.Response(200,json={"id":"native-123","choices":[{"message":{"content":"<think>hidden</think>In 2026, Lin Zhou set sail."},"finish_reason":"stop"}],"usage":{"prompt_tokens":200,"completion_tokens":12}})
    model=ModelClient(settings,store,httpx.MockTransport(endpoint))
    try:
        result=await model.translate(*job_and_chunk(store))
        assert result["translation"]=="In 2026, Lin Zhou set sail."
        assert attempts[0]["chat_template_kwargs"]=={"enable_thinking":False}
        assert attempts[0]["model"]==settings.model
        calls=store.calls(store.list_jobs()[0]["id"])
        assert len(calls)==2 and calls[0]["status"]=="error" and calls[1]["request_id"]=="native-123"
        assert calls[0]["completion_tokens"] is None and calls[1]["completion_tokens"]==12
    finally:
        await model.close()


async def test_transport_retries_are_bounded(settings,store):
    async def endpoint(request):
        if request.url.path.endswith("tokenize"):return httpx.Response(404)
        raise httpx.ConnectError("offline")
    model=ModelClient(settings,store,httpx.MockTransport(endpoint))
    job,chunk=job_and_chunk(store)
    try:
        with pytest.raises(TransientModelError):await model.translate(job,chunk)
        assert len(store.calls(job["id"]))==3
        assert all(c["completion_tokens"] is None for c in store.calls(job["id"]))
    finally:await model.close()


async def test_context_budget_rejects_before_generation(settings,store):
    async def endpoint(request):
        return httpx.Response(200,json={"count":settings.context_window})
    model=ModelClient(settings,store,httpx.MockTransport(endpoint))
    job,chunk=job_and_chunk(store)
    try:
        with pytest.raises(ValueError,match="上下文预算"):await model.translate(job,chunk)
        assert not store.calls(job["id"])
    finally:await model.close()


async def test_permanent_error_not_retried(settings,store):
    async def endpoint(request):
        if request.url.path.endswith("tokenize"):return httpx.Response(404)
        return httpx.Response(400,json={"error":"bad model"})
    model=ModelClient(settings,store,httpx.MockTransport(endpoint))
    job,chunk=job_and_chunk(store)
    try:
        with pytest.raises(ValueError,match="HTTP 400"):await model.translate(job,chunk)
        assert len(store.calls(job["id"]))==1
    finally:await model.close()

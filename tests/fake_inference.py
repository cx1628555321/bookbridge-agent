"""Loopback-only synthetic endpoint for browser integration tests, not a model."""
import asyncio
import json
import re

from fastapi import FastAPI, Request

app=FastAPI()


@app.get("/v1/models")
async def models():return {"data":[{"id":"synthetic-test-model"}]}


@app.post("/tokenize")
async def tokenize():return {"count":500}


@app.post("/v1/chat/completions")
async def translate(request:Request):
    body=await request.json();payload=json.loads(body["messages"][-1]["content"])
    await asyncio.sleep(0.4)
    paragraphs=re.split(r"\n\s*\n",payload["source_text"].strip())
    content="\n\n".join(f"Passage {i+1}: Lin Zhou returned to Qingshi Town and discovered the story of Star River. The old library kept careful records of the journey, and the travellers prepared for a new beginning beside the quiet water." for i,_ in enumerate(paragraphs))
    numbers=sorted(set(re.findall(r"\d+(?:\.\d+)?",payload["source_text"])))
    if numbers:content+="\nRecorded numbers: "+", ".join(numbers)
    return {"id":"synthetic-response","choices":[{"message":{"content":content},"finish_reason":"stop"}],"usage":{"prompt_tokens":500,"completion_tokens":120}}

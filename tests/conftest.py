import re

import pytest

from bookbridge.config import Settings
from bookbridge.store import Store


class FakeModel:
    """Synthetic fixture. It exercises control flow, not translation quality."""
    def __init__(self, settings=None, store=None, responses=None):
        self.responses = list(responses or [])
        self.invocations = []

    async def translate(self, job, chunk, previous="", feedback=None):
        self.invocations.append({"idx": chunk["idx"], "previous": previous, "feedback": feedback})
        if self.responses:
            response = self.responses.pop(0)
            if isinstance(response, Exception):
                raise response
            return response
        paragraphs = re.split(r"\n\s*\n", chunk["source"].strip())
        text = "\n\n".join("A quiet journey begins in the old town, where the travellers gather beside the river and prepare to set out." for _ in paragraphs)
        return {"translation": text, "finish_reason": "stop"}

    async def health(self):
        return {"ready": True, "model": "synthetic-test-model"}

    async def close(self):
        pass


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path)


@pytest.fixture
def store(settings):
    return Store(settings.data_dir)

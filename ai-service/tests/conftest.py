import os

os.environ["PRELOAD_MODELS"] = "false"  # tests must never download models
import pytest
from fastapi.testclient import TestClient

from app.llm.base import LLMResult
from app.main import app, get_provider


class FakeProvider:
    name = "fake"

    def __init__(self):
        self.calls = []
        self.next = LLMResult(reply_text="Namaste!")

    def complete(self, system, messages, tools):
        self.calls.append((system, messages, tools))
        return self.next


@pytest.fixture
def fake():
    return FakeProvider()


@pytest.fixture
def client(fake):
    app.dependency_overrides[get_provider] = lambda: fake
    yield TestClient(app)
    app.dependency_overrides.clear()

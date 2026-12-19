import runpy
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import requests
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from tests.utils.api import HEALTH, validate


def test_generation_settings(monkeypatch):
    from backend.app import config

    monkeypatch.setattr(config, "LLM_MAX_TOKENS", 1536)
    monkeypatch.setattr(config, "LLM_REASONING_EFFORT", "low")
    # The isolated bootstrap replaces get_llm, so load the factory with a spy.
    with patch("langchain_groq.ChatGroq") as provider:
        runpy.run_path("backend/app/services/llm.py")["get_llm"]()
    assert provider.call_args.kwargs["max_tokens"] == 1536
    assert provider.call_args.kwargs["reasoning_effort"] == "low"


def test_summary_availability_and_contract(api_client, monkeypatch):
    from backend.app.routes import summary

    started = threading.Event()
    release = threading.Event()

    def delayed(**kwargs):
        started.set()
        release.wait(15)
        return [{"text": "Synthetic memo"}]

    monkeypatch.setattr(summary, "retrieve_chunks", delayed)
    malformed = RunnableLambda(lambda prompt: AIMessage(content='{"topics":"wrong"}'))
    monkeypatch.setattr(summary, "get_llm", lambda: malformed)
    payload = {"collection_name": "Sample", "filename": "Sample.pdf"}
    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(api_client.post, "/api/summary", payload)
        try:
            assert started.wait(10)
            with requests.Session() as session:
                session.trust_env = False
                validate(session.get(api_client.origin + "/", timeout=5), 200, HEALTH)
            assert not pending.done()
        finally:
            release.set()
        error = validate(pending.result(), 502, {"detail": str})
        assert error["detail"] == "Invalid summary response."

"""Test-only ASGI entry point. Import the routers after substituting the provider."""
import json
import os
import re

import groq
import httpx
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

if os.environ.get("TEST_ENVIRONMENT") != "isolated":
    raise RuntimeError("This bootstrap requires the isolated test environment")

from backend.app.services import llm, vector_store


def completion(prompt):
    mode = os.getenv("TEST_PROVIDER_MODE", "success")
    request = httpx.Request("POST", "https://provider.invalid")
    if mode == "timeout":
        raise groq.APITimeoutError(request=request)
    if mode == "connection":
        raise groq.APIConnectionError(request=request)
    if mode in {"auth", "rate"}:
        status, error = (401, groq.AuthenticationError) if mode == "auth" else (429, groq.RateLimitError)
        raise error("Synthetic provider failure", response=httpx.Response(status, request=request), body=None)
    value = prompt.to_string()
    if mode == "empty":
        content = ""
    elif mode == "malformed":
        content = "Synthetic malformed response"
    elif mode != "success":
        raise ValueError("Unknown TEST_PROVIDER_MODE")
    elif "CONTEXT FROM DOCUMENTS:" in value:
        context = value.split("CONTEXT FROM DOCUMENTS:", 1)[1].split("USER QUESTION:", 1)[0]
        first = re.search(r"\[(S\d+)\] Source: [^\n]+\n(.+?)(?:\n\n---|\Z)", context, re.S)
        content = (f"{first[2].strip()} [{first[1]}]" if first else
                   "I could not find this information in the provided documents")
    elif "valid JSON" in value:
        content = json.dumps(dict(tldr="Synthetic document summary", topics=[], entities=[],
                                  dates=[], difficulty="General", doc_type="Report", language="English"))
    else:
        content = "What else does the document say?"
    return AIMessage(content=content)


llm.get_llm = lambda http_client=None: RunnableLambda(completion)
vector_store.RERANKER_MODEL = "/opt/test-models/reranker"
from backend.main import app

import logging
import re
from datetime import timedelta
from unittest.mock import Mock

import pytest
import requests

from tests.utils.api import ApiClient, CHAT, HEALTH, validate
from tests.utils.config import settings
from tests.utils.documents import corpus, generate_documents

pytestmark = pytest.mark.unit


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("TEST_ENVIRONMENT", "isolated")
    monkeypatch.setenv("TEST_BACKEND_URL", "http://backend.invalid")
    return settings()


def response(body=b'{"status":"ready","docs":"example"}'):
    result = requests.Response()
    result.status_code = 200
    result.headers["Content-Type"] = "application/json; charset=utf-8"
    result._content = body
    result.elapsed = timedelta(milliseconds=12)
    return result


def test_no_implicit_target(monkeypatch):
    monkeypatch.delenv("TEST_ENVIRONMENT", raising=False)
    monkeypatch.delenv("TEST_BACKEND_URL", raising=False)
    cfg = settings()
    with pytest.raises(ValueError, match="isolated"):
        ApiClient(cfg, Mock())


@pytest.mark.parametrize(("key", "value"), [
    ("TEST_REQUEST_TIMEOUT", "nan"), ("TEST_REQUEST_TIMEOUT", "0"),
    ("TEST_ARTIFACT_DIR", "backend/documents"), ("TEST_PERFORMANCE", "sometimes"),
    ("TEST_HEADLESS", "no"), ("TEST_BACKEND_URL", "https://name@example.invalid"),
    ("TEST_FRONTEND_URL", "https://example.invalid/path"),
])
def test_invalid_settings(monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        settings()


def test_mock_requests(config, caplog, tmp_path):
    session = Mock()
    session.request.return_value = response()
    client = ApiClient(config, session, tmp_path)
    headers = {"Authorization": "private-placeholder", "X-Api-Key": "private-placeholder"}
    with caplog.at_level(logging.INFO):
        result = client.get(headers)
        session.request.assert_called_with("GET", config.backend + "/", headers=headers,
                                           timeout=config.timeout, allow_redirects=False)
        assert validate(result, 200, HEALTH, max_seconds=1)["status"] == "ready"
        for path in ("/api/chat", "/api/chat-multi", "/api/summary"):
            client.post(path, {"question": "private-placeholder"}, headers)
            assert session.request.call_args.args == ("POST", config.backend + path)
            assert session.request.call_args.kwargs["json"] == {"question": "private-placeholder"}
        file = tmp_path / "sample.pdf"
        file.write_bytes(b"private-placeholder")
        client.upload(file, headers)
        assert session.request.call_args.args == ("POST", config.backend + "/api/upload")
        name, stream, mime = session.request.call_args.kwargs["files"]["file"]
        assert (name, mime, stream.closed) == ("sample.pdf", "application/pdf", True)
    assert "private-placeholder" not in caplog.text
    assert "/api/upload -> 200" in caplog.text
    assert session.trust_env is False


def test_refuse_unknown_route(config):
    session = Mock()
    with pytest.raises(ValueError):
        ApiClient(config, session).post("/api/delete", {})
    session.request.assert_not_called()


@pytest.mark.parametrize("fault", ["status", "mime", "budget", "invalid", "missing", "type"])
def test_validation_rejects_invalid_response(fault):
    result = response()
    if fault == "status":
        result.status_code = 500
    elif fault == "mime":
        result.headers["Content-Type"] = "text/html"
    elif fault == "invalid":
        result._content = b"broken"
    elif fault == "missing":
        result._content = b"{}"
    elif fault == "type":
        result._content = b'{"status":false,"docs":"example"}'
    with pytest.raises(AssertionError):
        validate(result, 200, HEALTH, max_seconds=0.001 if fault == "budget" else 1)


def test_nested_schema():
    body = b'{"question":"q","answer":"a","sources":[{"file":true}],"followup_questions":[]}'
    with pytest.raises(AssertionError, match=r"sources\[\].file"):
        validate(response(body), 200, CHAT)


def test_labels_and_pdf_pages(synthetic_documents, references, tmp_path):
    for name, passages in corpus()["documents"].items():
        path = synthetic_documents[name]
        assert path.is_relative_to(tmp_path)
        data = path.read_bytes()
        assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
        assert len(re.findall(rb"/Type /Page\b", data)) == len(passages)
        for passage in filter(None, passages):
            assert passage.encode() in data
    for case in references:
        if case["abstain"]:
            assert case["citation"] is None and not case["facts"]
        else:
            passage = corpus()["documents"][case["document"]][case["page"] - 1]
            assert case["passage"] == passage
            assert case["citation"] == {"file": case["document"], "page": str(case["page"])}
            assert all(fact.lower() in passage.lower() for fact in case["facts"])


def test_invalid_fixture_types(synthetic_documents):
    paths = synthetic_documents
    assert paths["Empty.pdf"].stat().st_size == 0
    assert not paths["Broken.pdf"].read_bytes().rstrip().endswith(b"%%EOF")
    assert not paths["Unsupported.txt"].read_bytes().startswith(b"%PDF-")
    assert paths["Wrong.txt"].read_bytes() == paths["Aurora.pdf"].read_bytes()
    with pytest.raises(FileExistsError):
        generate_documents(paths["Empty.pdf"].parent)


def test_upload_refuses_outside_fixture(config, tmp_path):
    session = Mock()
    client = ApiClient(config, session, tmp_path / "allowed")
    with pytest.raises(ValueError, match="temporary fixture"):
        client.upload(tmp_path / "outside.pdf")
    session.request.assert_not_called()

import math
from pathlib import Path

import pytest

from tests.api.test_health_api import test_backend_health
from tests.utils.api import CHAT, SUMMARY, UPLOAD, validate
from tests.utils.documents import corpus

pytestmark = pytest.mark.integration
QUESTION = "How much annual leave does Aurora provide?"


@pytest.fixture
def indexed(api_client, synthetic_documents):
    return validate(api_client.upload(synthetic_documents["Aurora.pdf"]), 200, UPLOAD)


def test_valid_upload(indexed):
    assert indexed["filename"] == "Aurora.pdf"
    assert indexed["collection_name"] == "Aurora"
    assert indexed["total_pages"] == indexed["total_chunks"] == 2


def test_invalid_upload(api_client, synthetic_documents):
    error = validate(api_client.upload(synthetic_documents["Unsupported.txt"]), 400, {"detail": str})
    assert error["detail"] == "Only PDF files are allowed."


def test_failed_replacement(api_client, synthetic_documents, indexed, monkeypatch):
    from backend.app.config import DOCUMENTS_PATH
    from backend.app.routes import upload
    from backend.app.services.vector_store import search_chunks

    original = synthetic_documents["Aurora.pdf"]
    saved = Path(DOCUMENTS_PATH) / original.name
    before = original.read_bytes()
    original.write_bytes(synthetic_documents["Boreal.pdf"].read_bytes())

    def fail_write(**kwargs):
        raise RuntimeError("Injected indexing failure")

    monkeypatch.setattr(upload, "store_chunks", fail_write)
    validate(api_client.upload(original), 500, {"detail": str})
    hits = search_chunks(QUESTION, "Aurora", top_k=1)
    assert saved.is_file() and saved.read_bytes() == before
    assert "24 days" in hits[0]["text"]


def test_chat(api_client, indexed):
    result = validate(api_client.post("/api/chat", {"collection_name": "Aurora", "question": QUESTION}), 200, CHAT)
    assert result["question"] == QUESTION and "24 days" in result["answer"]


def test_missing_collection(api_client):
    result = validate(api_client.post("/api/chat", {"collection_name": "Absent", "question": QUESTION}), 200, CHAT)
    assert result["sources"] == [] and "No relevant information" in result["answer"]


def test_source_citation(api_client, indexed, references):
    ref = next(r for r in references if r["document"] == "Aurora.pdf" and r["page"] == 2)
    payload = {"collection_name": "Aurora", "question": ref["question"]}
    result = validate(api_client.post("/api/chat", payload), 200, CHAT)
    assert ref["answer"] in result["answer"] and "Aurora.pdf, Page 2" in result["answer"]
    assert any(s["file"] == ref["document"] and s["page"] == "2" and ref["passage"] in s["preview"]
               for s in result["sources"])


def test_multi_document(api_client, indexed, synthetic_documents):
    validate(api_client.upload(synthetic_documents["Boreal.pdf"]), 200, UPLOAD)
    payload = {"collection_names": ["Aurora", "Boreal"], "question": "How much annual leave does Boreal provide?"}
    result = validate(api_client.post("/api/chat-multi", payload), 200, CHAT)
    assert "18 days" in result["answer"] and result["sources"][0]["file"] == "Boreal.pdf"


def test_summary(api_client, indexed):
    payload = {"collection_name": "Aurora", "filename": "Aurora.pdf"}
    result = validate(api_client.post("/api/summary", payload), 200, SUMMARY)
    assert result["tldr"] == "Synthetic document summary"


def test_missing_summary(api_client):
    payload = {"collection_name": "Missing", "filename": "Missing.pdf"}
    error = validate(api_client.post("/api/summary", payload), 404, {"detail": str})
    assert error["detail"] == "No chunks found."


def test_chunk_generation():
    from backend.app.services.chunking import create_chunks

    texts = corpus()["documents"]["Aurora.pdf"]
    pages = [dict(text=text, source="Aurora.pdf", page_number=i) for i, text in enumerate(texts, 1)]
    assert create_chunks(pages) == [dict(page, chunk_index=i) for i, page in enumerate(pages)]


def test_document_embeddings():
    from backend.app.services.embeddings import get_embedding_model

    vectors = get_embedding_model().embed_documents(corpus()["documents"]["Aurora.pdf"])
    assert len(vectors) == 2 and vectors[0] != vectors[1]
    assert all(any(vector) and all(map(math.isfinite, vector)) for vector in vectors)


def test_embedding_dimension():
    from backend.app.services.embeddings import get_embedding_model

    model = get_embedding_model()
    assert len(model.embed_query(QUESTION)) == len(model.embed_documents([QUESTION])[0]) == 384


def test_vector_storage_and_retrieval(indexed):
    from backend.app.services.vector_store import get_collection, search_chunks

    assert get_collection("Aurora").count() == 2
    hit = search_chunks(QUESTION, "Aurora", top_k=1)[0]
    assert hit["text"] == corpus()["documents"]["Aurora.pdf"][0] and hit["page_number"] == "1"


def test_mocked_llm():
    from backend.app.services.llm import generate_answer

    context = "[S1] Source: Aurora.pdf | Page 1\nAnnual leave is 24 days."
    assert generate_answer(context, QUESTION) == "Annual leave is 24 days. [S1]"


def test_provider_error(api_client, indexed, monkeypatch):
    monkeypatch.setenv("TEST_PROVIDER_MODE", "rate")
    payload = {"collection_name": "Aurora", "question": QUESTION}
    error = validate(api_client.post("/api/chat", payload), 429, {"detail": str})
    assert "busy" in error["detail"]

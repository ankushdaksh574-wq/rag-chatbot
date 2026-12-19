import os
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

import pytest

from tests.evaluation.metrics import fact_score, normalize, rank_scores
from tests.phase4.conftest import isolated_server
from tests.utils.api import CHAT, UPLOAD, validate
from tests.utils.documents import generate_documents

pytestmark = pytest.mark.evaluation
data = json.loads((Path(__file__).parents[1] / "test_data/evaluation_dataset.json").read_text())
targets = {"hit@5": .90, "recall@5": .80, "mrr": .75, "facts": .90, "citation": .90}


def timed(function, *args, **kwargs):
    start = perf_counter()
    result = function(*args, **kwargs)
    return result, round((perf_counter() - start) * 1000, 3)


@pytest.fixture(scope="module")
def baseline(isolated_server, tmp_path_factory):
    import requests
    from backend.app.services import vector_store as store
    from backend.app.services.chunking import create_chunks
    from backend.app.services.pdf_loader import load_pdf
    from tests.utils.api import ApiClient
    from tests.utils.config import settings

    root = tmp_path_factory.mktemp("policies")
    files = generate_documents(root / "pdfs", data["documents"])
    model, init = timed(store.get_embedding_model)
    _, rerank_init = timed(store.get_reranker)
    report = dict(provider="Phase 3 echo", embedding_init_ms=init, reranker_init_ms=rerank_init,
                  documents={}, questions=[], live="pending")
    with requests.Session() as session:
        client = ApiClient(settings(), session, root)
        for name, path in files.items():
            pages, pdf = timed(load_pdf, str(path))
            chunks, chunk = timed(create_chunks, pages)
            texts = data["documents"][name]
            vectors, embedding = timed(model.embed_documents, texts)
            response, upload = timed(client.upload, path)
            validate(response, 200, UPLOAD)
            records = store.get_collection(path.stem).get(include=["documents", "metadatas", "embeddings"])
            expected = [(text, name, str(i)) for i, text in enumerate(texts, 1)]
            stored = [(t, m["source"], m["page_number"]) for t, m in zip(records["documents"], records["metadatas"])]
            report["documents"][name] = dict(pdf_ms=pdf, chunk_ms=chunk, embedding_ms=embedding,
                upload_ms=upload, stored=sorted(stored) == sorted(expected),
                extracted=[(p["text"], p["source"], str(p["page_number"])) for p in pages] == expected,
                preserved=[c["text"] for c in chunks] == texts,
                consistent=len(vectors) == len(records["ids"]) == len(texts) and all(
                    len(v) == 384 and max(abs(a-b) for a,b in zip(v, vectors[texts.index(t)])) < 1e-5
                    for t,v in zip(records["documents"], records["embeddings"])))
    yield report
    rows = report["questions"]
    positive = [r for r in rows if "after" in r]
    if positive:
        for stage in ("before", "after"):
            report[stage] = {k: mean(r[stage][k] for r in positive) for k in positive[0][stage]}
        for key in ("facts", "citation", "sufficient", "copied", "relevant", "correct"):
            report[key] = mean(r[key] for r in positive)
        report["failed_targets"] = [k for k,v in targets.items() if report["after"].get(k, report.get(k)) < v]
        report["mean_ms"] = {k: mean(r[k] for r in rows) for k in rows[0] if k.endswith("_ms")}
    Path("/reports", os.getenv("EVALUATION_REPORT", "phase72-after") + ".json").write_text(json.dumps(report, indent=2))


def test_components(baseline):
    for doc in baseline["documents"].values():
        for check in ("extracted", "preserved", "consistent", "stored"):
            assert doc[check], check


@pytest.mark.parametrize("case", data["cases"], ids=lambda c: c["id"])
def test_quality(case, baseline, api_client, monkeypatch):
    row = evaluate_case(case, baseline, api_client, monkeypatch)
    assert row["correct"], f'{case["id"]} expected {case["expected"]}, received {row["answer"]}'


def evaluate_case(case, baseline, api_client, monkeypatch):
    from backend.app.routes import chat
    from backend.app.services import vector_store as store

    row = {"id": case["id"], "category": case["category"]}
    select = chat.select_chat_context

    def observe_selection(chunks):
        selected = select(chunks)
        row["selected"] = [key(c) for c in selected]
        return selected

    monkeypatch.setattr(chat, "select_chat_context", observe_selection)
    rank = store.rerank_chunks
    generate = chat.generate_answer
    names = case["collections"]
    refs = {r["file"] + ":" + r["page"] for r in case["references"]}

    def key(c):
        return c["source"] + ":" + c["page_number"]

    def observe_rank(query, chunks, top_k):
        # Compare the same candidate pool, preserving the API's context limit.
        row["before_ids"] = [key(c) for c in sorted(chunks, key=lambda c: c["distance"])]
        ordered, row["rerank_ms"] = timed(rank, query, chunks, len(chunks))
        row["after_ids"] = [key(c) for c in ordered]
        row["scores"] = [c.get("rerank_score") for c in ordered]
        row["reranked"] = all("rerank_score" in c for c in ordered)
        row["metadata_ok"] = all(c["collection"] in names and c["source"] == c["collection"] + ".pdf"
            and c["text"] == data["documents"][c["source"]][int(c["page_number"]) - 1] for c in ordered)
        return ordered[:top_k]

    def observe_answer(**kwargs):
        row["context"] = kwargs["context"]
        answer, row["generation_ms"] = timed(generate, **kwargs)
        return answer

    def observe_search(*args, **kwargs):
        result, elapsed = timed(search, *args, **kwargs)
        row["retrieval_ms"] = elapsed - row["rerank_ms"]
        row["selected"] = [key(c) for c in result]
        return result

    multi = len(names) > 1
    method = "retrieve_chunks_from_many" if multi else "retrieve_chunks"
    search = getattr(chat, method)
    monkeypatch.setattr(store, "rerank_chunks", observe_rank)
    monkeypatch.setattr(chat, method, observe_search)
    monkeypatch.setattr(chat, "generate_answer", observe_answer)
    payload = {"question": case["question"]}
    if multi:
        payload["collection_names"] = names
    else:
        payload["collection_name"] = names[0]
    response, row["end_to_end_ms"] = timed(api_client.post, "/api/chat-multi" if multi else "/api/chat", payload)
    result = validate(response, 200, CHAT)
    answer = row["answer"] = result["answer"]
    sources = result["sources"]
    cited = {s["file"] + ":" + s["page"] for s in sources}
    row["citations"] = sorted(cited)
    row["duplicates"] = len(row["after_ids"]) - len(set(row["after_ids"]))
    row["irrelevant"] = sorted(set(row["selected"]) - refs)
    row["missing"] = sorted(refs - set(row["selected"]))
    row["copied"] = bool(sources) and all(s["preview"] in row["context"] and
        normalize(s["preview"]) in normalize(answer) for s in sources)
    if refs:
        for stage in ("before", "after"):
            row[stage+"_first"], row[stage] = rank_scores(row[stage+"_ids"], refs)
        row["facts"] = fact_score(answer.split("(Source:")[0], case["facts"])
        row["sufficient"] = not row["missing"]
        row["relevant"] = bool(cited & refs)
        row["citation"] = cited == refs and all(any(s["preview"] == r["passage"] and
            s["file"] == r["file"] and s["page"] == r["page"] for s in sources) for r in case["references"])
        row["correct"] = row["facts"] == 1 and row["citation"] and row["copied"]
    else:
        row["abstained"] = "could not find" in answer.lower() and not sources
        row["correct"] = row["abstained"]
    baseline["questions"].append(row)
    assert row["metadata_ok"] and row["reranked"] and not row["duplicates"]
    return row

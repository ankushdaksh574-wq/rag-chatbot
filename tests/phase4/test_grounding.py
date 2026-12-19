import pytest


@pytest.mark.parametrize("reply", [
    "No citation",
    "Unverified [S99]",
    "Mixed [S1] [S2]",
    "I could not find this information in the provided documents [S1]",
])
def test_unsupported_citation(reply):
    from backend.app.services.retriever import NO_EVIDENCE, resolve_citations

    chunk = dict(source="Sample.pdf", page_number="1", text="A synthetic example.")
    assert resolve_citations(reply, [chunk]) == (NO_EVIDENCE, [])


def test_evidence_across_documents():
    from backend.app.services.retriever import select_chat_context, resolve_citations

    first = dict(source="One.pdf", page_number="3", text="One item.", rerank_score=8)
    other = dict(source="Two.pdf", page_number="5", text="Two items.", rerank_score=1)
    noise = dict(first, text="Other material.", page_number="4", rerank_score=2)
    selected = select_chat_context([first, noise, other])
    assert selected == [first, other]
    _, sources = resolve_citations("Three total [S1][S2]", selected)
    assert [(s["file"], s["page"]) for s in sources] == [("One.pdf", "3"), ("Two.pdf", "5")]


def test_distance_fallback():
    from backend.app.services.retriever import select_chat_context

    chunks = [dict(source="One.pdf", distance=d) for d in (0.2, 0.3)]
    assert select_chat_context(chunks) == chunks

import re

from backend.app.services.vector_store import search_chunks, search_multiple_collections


# ---------------------------------------------
# Step 1: Find the chunks that match the question
# ---------------------------------------------
def retrieve_chunks(query: str, collection_name: str = "default", top_k: int = 5) -> list[dict]:
    """Search ONE pdf and return the best chunks."""
    return search_chunks(query=query, collection_name=collection_name, top_k=top_k)


def retrieve_chunks_from_many(query: str, collection_names: list[str], top_k: int = 5) -> list[dict]:
    """Search SEVERAL pdfs together and return the best chunks overall."""
    return search_multiple_collections(query=query, collection_names=collection_names, top_k=top_k)


# ---------------------------------------------
# Step 2: Turn chunks into text for the LLM
# ---------------------------------------------
def select_chat_context(chunks: list[dict]) -> list[dict]:
    """Trim weak tails, retaining the best available passage per document."""
    if not chunks or any("rerank_score" not in chunk for chunk in chunks):
        return chunks

    cutoff = max(0.0, chunks[0]["rerank_score"] - 4.0)
    selected = []
    seen = set()
    for chunk in chunks:
        document = chunk["source"]
        if document not in seen or chunk["rerank_score"] >= cutoff:
            selected.append(chunk)
            seen.add(document)
    return selected


def format_context(chunks: list[dict], with_labels: bool = True) -> str:
    """
    Join the chunks into one text block for the LLM prompt.

    with_labels=True  -> every chunk starts with a numbered passage label
                         so the LLM knows where each piece of text came from.
    with_labels=False -> plain text only (used for the summary card).
    """
    if not chunks:
        return "No relevant information found in the documents."

    if not with_labels:
        return "\n\n".join(chunk["text"] for chunk in chunks)

    parts = []
    for index, chunk in enumerate(chunks, start=1):
        label = f"[S{index}] Source: {chunk['source']} | Page {chunk['page_number']}"
        parts.append(f"{label}\n{chunk['text']}")

    return "\n\n---\n\n".join(parts)


# ---------------------------------------------
# Step 3: Build the sources list shown in the UI
# ---------------------------------------------
NO_EVIDENCE = "I could not find this information in the provided documents."


def resolve_citations(answer: str, chunks: list[dict]) -> tuple[str, list[dict]]:
    """Expand passage IDs and collect the cited text for each source card."""
    if "could not find this information in the provided documents" in answer.lower():
        return NO_EVIDENCE, []

    sources = {}
    seen_ids = set()
    invalid = False

    def replace_marker(match):
        nonlocal invalid
        index = int(match.group(1))
        if not 1 <= index <= len(chunks):
            invalid = True
            return ""
        chunk = chunks[index - 1]
        if not chunk.get("source") or not chunk.get("page_number") or not chunk.get("text", "").strip():
            invalid = True
            return ""
        key = (chunk["source"], chunk["page_number"])
        if index not in seen_ids:
            seen_ids.add(index)
            passage = chunk["text"].strip()
            if key in sources:
                sources[key]["preview"] += "\n\n" + passage  
            else:
                sources[key] = {
                    "file": key[0],
                    "page": key[1],
                    "preview": passage,
                    "score": round(chunk.get("rerank_score", 0), 3),
                }
        return f"(Source: {key[0]}, Page {key[1]})"

    answer = re.sub(r"[\[\u3010\uff3b]\s*S(\d{1,6})\s*[\]\u3011\uff3d]", replace_marker, answer, flags=re.IGNORECASE)
    if invalid or not sources:
        return NO_EVIDENCE, []
    return answer.strip(), list(sources.values())

from backend.app.services.vector_store import search_chunks


# =============================================
#   Retrieve Relevant Chunks
#   - Fetches chunks related to the user's query
# =============================================
def retrieve_relevant_chunks(
    query: str,
    collection_name: str = "default",
    top_k: int = 5
) -> list[dict]:
   

    # Retrieve similar chunks from the vector store
    chunks = search_chunks(
        query=query,
        collection_name=collection_name,
        top_k=top_k
    )

    return chunks


# =============================================
#   Convert Chunks into Context
#   - Creates a readable context for the LLM
# =============================================
def format_context(chunks: list[dict]) -> str:
    

    if not chunks:
        return "No relevant information found in the documents."

    context_parts = []

    for i, chunk in enumerate(chunks, start=1):
        context_parts.append(
            f"[Source {i}: {chunk['source']} | Page {chunk['page_number']}]\n"
            f"{chunk['text']}"
        )

    # Combine all context sections
    context = "\n\n---\n\n".join(context_parts)

    return context


# =============================================
#   Generate Source List
#   - Creates a unique list of document sources
# =============================================
def get_sources(chunks: list[dict]) -> list[str]:
   
    sources = []

    for chunk in chunks:
        source = f"{chunk['source']} (Page {chunk['page_number']})"

        # Avoid duplicate entries
        if source not in sources:
            sources.append(source)

    return sources

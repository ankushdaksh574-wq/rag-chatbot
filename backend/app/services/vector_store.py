import logging

import chromadb
from chromadb.errors import NotFoundError
from sentence_transformers import CrossEncoder

from backend.app.services.publication import locked_index
from backend.app.config import CHROMA_DB_PATH
from backend.app.services.embeddings import get_embedding_model

logger = logging.getLogger(__name__)

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# The reranker is loaded only once and reused (loading it is slow)
_reranker = None


# ---------------------------------------------
# ChromaDB helpers
# ---------------------------------------------
def get_collection(collection_name: str = "default"):
    """Open a collection (one PDF = one collection). Create it if missing."""
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def get_collection_source(collection_name: str) -> str | None:
    """Return the PDF file name saved in a collection, or None if it does not exist or is empty."""
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

    try:
        collection = client.get_collection(collection_name)
    except NotFoundError:
        return None

    result = collection.get(limit=1, include=["metadatas"])
    metadatas = result["metadatas"]

    if not metadatas:
        return None
    return metadatas[0].get("source")


def delete_collection(collection_name: str) -> None:
    """Delete a collection and all its chunks. Does nothing if it does not exist."""
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

    try:
        client.delete_collection(collection_name)
    except NotFoundError:
        pass


def store_chunks(texts: list[str], metadatas: list[dict], collection_name: str = "default") -> int:
    """Convert chunks to vectors and save them in ChromaDB. Returns chunk count."""
    collection = get_collection(collection_name)
    embedding_model = get_embedding_model()

    ids = [f"{collection_name}_chunk_{i}" for i in range(len(texts))]
    vectors = embedding_model.embed_documents(texts)

    # upsert = add new chunks, or update them if the same PDF is uploaded again
    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=vectors,
        metadatas=metadatas,
    )
    return len(texts)


@locked_index()
def find_similar_chunks(collection_name: str, query_vector: list[float], how_many: int) -> list[dict]:
    """Ask ChromaDB for the chunks closest to the question vector."""
    client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

    # Only open an existing collection. get_or_create here would silently create
    # an empty collection for every unknown name that a user sends.
    try:
        collection = client.get_collection(collection_name)
    except NotFoundError:
        return []

    # Don't ask for more chunks than the collection actually has
    how_many = min(how_many, collection.count())
    if how_many == 0:
        return []

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=how_many,
        include=["documents", "metadatas", "distances"],
    )

    # Chroma returns lists inside lists (one list per query), so take [0]
    texts = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    chunks = []
    for text, meta, distance in zip(texts, metadatas, distances):
        chunks.append({
            "text": text,
            "source": meta.get("source", "unknown"),
            "page_number": meta.get("page_number", "unknown"),
            "distance": distance,  # lower = more similar
            "collection": collection_name,
        })
    return chunks


# ---------------------------------------------
# Reranking
# ---------------------------------------------
def get_reranker() -> CrossEncoder:
    """Load the reranker model the first time, then reuse it."""
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder(RERANKER_MODEL, device="cpu")
    return _reranker


def rerank_chunks(query: str, chunks: list[dict], top_k: int) -> list[dict]:
    """
    Vector search is fast but rough. The reranker reads the question and each
    chunk together and gives a better relevance score. We keep the best top_k.
    """
    if not chunks:
        return []

    try:
        reranker = get_reranker()
        scores = reranker.predict([(query, chunk["text"]) for chunk in chunks])

        for chunk, score in zip(chunks, scores):
            chunk["rerank_score"] = float(score)

        chunks.sort(key=lambda chunk: chunk["rerank_score"], reverse=True)  # high score first

    except Exception as error:
        # If the reranker fails, still return sensible results (closest vectors first)
        logger.warning(f"Reranking failed, sorting by distance instead: {error}")
        chunks.sort(key=lambda chunk: chunk["distance"])

    return chunks[:top_k]


# ---------------------------------------------
# Search functions (used by the chat / summary routes)
# ---------------------------------------------
def search_chunks(query: str, collection_name: str = "default", top_k: int = 5) -> list[dict]:
    """Search inside ONE pdf and return the top_k best chunks."""
    query_vector = get_embedding_model().embed_query(query)

    # Fetch extra candidates first, the reranker will pick the best ones
    candidate_count = min(max(top_k * 3, 10), 20)
    candidates = find_similar_chunks(collection_name, query_vector, candidate_count)

    return rerank_chunks(query, candidates, top_k)


def search_multiple_collections(query: str, collection_names: list[str], top_k: int = 5) -> list[dict]:
    """Search inside SEVERAL pdfs together and return the top_k best chunks overall."""
    query_vector = get_embedding_model().embed_query(query)

    candidate_count = min(top_k * 2, 10)
    all_candidates = []

    for collection_name in collection_names:
        try:
            all_candidates += find_similar_chunks(collection_name, query_vector, candidate_count)
        except Exception as error:
            # One broken PDF should not break the whole search
            logger.error(f"Could not search '{collection_name}': {error}")

    # Rerank chunks from all PDFs together so the best ones win, whichever PDF they came from
    return rerank_chunks(query, all_candidates, top_k) 
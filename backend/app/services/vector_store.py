import chromadb
from backend.app.config import CHROMA_DB_PATH
from backend.app.services.embeddings import get_embedding_model


# =============================================
#   ChromaDB Client Setup
#   - Creates a local persistent ChromaDB client
#   - Persistent = data saved on disk, survives restarts
#   - Data stored in CHROMA_DB_PATH (./chroma_db folder)
# =============================================
def get_chroma_client() -> chromadb.PersistentClient:
    return chromadb.PersistentClient(path=CHROMA_DB_PATH)


# =============================================
#   Get or Create Collection
#   - Collection = one group of chunks (one PDF's data)
#   - If collection exists → use it
#   - If collection does not exist → create new one
#   - To use different PDF → change collection_name
# =============================================
def get_or_create_collection(collection_name: str = "default"):
    client = get_chroma_client()
    collection = client.get_or_create_collection(
        name     = collection_name,
        metadata = {"hnsw:space": "cosine"}
    )
    return collection


# =============================================
#   Store Chunks in ChromaDB
#   - Called during PDF upload process
#   - Converts texts to vectors via HuggingFace API
#   - Saves vectors + metadata in ChromaDB
#   - To change collection → pass different collection_name
# =============================================
def store_chunks(
    texts           : list[str],
    metadatas       : list[dict],
    collection_name : str = "default"
) -> int:

    collection      = get_or_create_collection(collection_name)
    embedding_model = get_embedding_model()

    ids     = [f"{collection_name}_chunk_{i}" for i in range(len(texts))]
    vectors = embedding_model.embed_documents(texts)

    collection.add(
        ids        = ids,
        documents  = texts,
        embeddings = vectors,
        metadatas  = metadatas
    )

    return len(texts)


# =============================================
#   Search Similar Chunks
#   - Called during chat to find relevant chunks
#   - Converts query to vector → searches ChromaDB
#   - Returns top_k most similar chunks
#   - NO distance threshold — all top_k results returned
#   - To get more results → increase top_k (e.g. top_k=10)
#   - To get fewer results → decrease top_k (e.g. top_k=3)
#   - collection_name must match the uploaded PDF collection
# =============================================
def search_chunks(
    query           : str,
    collection_name : str = "default",
    top_k           : int = 5
) -> list[dict]:

    collection      = get_or_create_collection(collection_name)
    embedding_model = get_embedding_model()

    # Convert user question to vector
    query_vector = embedding_model.embed_query(query)

    # Search ChromaDB for most similar chunks
    results = collection.query(
        query_embeddings = [query_vector],
        n_results        = top_k,
        include          = ["documents", "metadatas", "distances"]
    )

    if not results["documents"][0]:
        return []

    # Format results — distance 0.0 = perfect match, 1.0 = unrelated
    chunks = []
    for i in range(len(results["documents"][0])):
        chunks.append({
            "text"        : results["documents"][0][i],
            "source"      : results["metadatas"][0][i].get("source", "unknown"),
            "page_number" : results["metadatas"][0][i].get("page_number", "unknown"),
            "distance"    : results["distances"][0][i]
        })

    return chunks


# =============================================
#   Search Across Multiple Collections
#   - Called when user selects 2+ documents
#   - Searches each collection separately
#   - Merges and sorts by distance (most relevant first)
# =============================================
def search_multiple_collections(
    query            : str,
    collection_names : list[str],
    top_k            : int = 5
) -> list[dict]:

    all_candidates  = []
    embedding_model = get_embedding_model()
    query_vector    = embedding_model.embed_query(query)

    for coll_name in collection_names:
        try:
            collection  = get_or_create_collection(coll_name)
            candidate_k = min(top_k * 2, 10)

            results = collection.query(
                query_embeddings = [query_vector],
                n_results        = candidate_k,
                include          = ["documents", "metadatas", "distances"]
            )

            if not results["documents"][0]:
                continue

            for i in range(len(results["documents"][0])):
                all_candidates.append({
                    "text"        : results["documents"][0][i],
                    "source"      : results["metadatas"][0][i].get("source", "unknown"),
                    "page_number" : results["metadatas"][0][i].get("page_number", "unknown"),
                    "distance"    : results["distances"][0][i],
                    "collection"  : coll_name
                })

        except Exception as e:
            print(f"Error searching collection '{coll_name}': {e}")
            continue

    if not all_candidates:
        return []

    # Sort by distance — lowest = most relevant
    all_candidates.sort(key=lambda x: x["distance"])

    return all_candidates[:top_k] 

# =============================================
#   Search Across MULTIPLE Collections (Multi-PDF)
#   - Called when user selects 2+ documents
#   - Searches each collection separately
#   - Merges and re-ranks ALL results together
#   - Returns best chunks across ALL documents
# =============================================
# =============================================
#   Search Across MULTIPLE Collections (Multi-PDF)
# =============================================
def search_multiple_collections(
    query: str,
    collection_names: list[str],
    top_k: int = 5
) -> list[dict]:

    all_candidates = []
    embedding_model = get_embedding_model()
    query_vector    = embedding_model.embed_query(query)

    for coll_name in collection_names:
        try:
            collection  = get_or_create_collection(coll_name)
            candidate_k = min(top_k * 2, 10)
            results = collection.query(
                query_embeddings = [query_vector],
                n_results        = candidate_k,
                include          = ["documents", "metadatas", "distances"]
            )
            if not results["documents"][0]:
                continue
            for i in range(len(results["documents"][0])):
                all_candidates.append({
                    "text"        : results["documents"][0][i],
                    "source"      : results["metadatas"][0][i].get("source", "unknown"),
                    "page_number" : results["metadatas"][0][i].get("page_number", "unknown"),
                    "distance"    : results["distances"][0][i],
                    "collection"  : coll_name
                })
        except Exception as e:
            print(f"Error searching '{coll_name}': {e}")
            continue

    if not all_candidates:
        return []

    try:
        reranker = get_reranker()
        pairs    = [(query, c["text"]) for c in all_candidates]
        scores   = reranker.predict(pairs)
        for c, score in zip(all_candidates, scores):
            c["rerank_score"] = float(score)
        all_candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
    except Exception as e:
        print(f"Reranking failed: {e}")

    return all_candidates[:top_k]
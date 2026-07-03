from langchain_huggingface import HuggingFaceEndpointEmbeddings
from backend.app.config import HUGGINGFACE_API_KEY, EMBEDDING_MODEL


# =============================================
#   Embedding Model Setup
#   - Uses Hugging Face API to generate embeddings
#   - Runs through the API, not locally
# =============================================
def get_embedding_model() -> HuggingFaceEndpointEmbeddings:
    """
    Creates an embedding model using the Hugging Face Inference API.

    Returns:
        HuggingFaceEndpointEmbeddings: Configured embedding model object.
    """

    embeddings = HuggingFaceEndpointEmbeddings(
        model=EMBEDDING_MODEL,  # e.g. "sentence-transformers/all-MiniLM-L6-v2"
        huggingfacehub_api_token=HUGGINGFACE_API_KEY
    )

    return embeddings


# =============================================
#   Convert Chunks into Embedding Inputs
#   - Extracts text and metadata from each chunk
# =============================================
def embed_chunks(chunks: list[dict]) -> tuple[list[str], list[dict]]:
    """
    Prepares chunk texts and metadata for embedding generation.

    Args:
        chunks: Output from chunking.py
                Example:
                [
                    {
                        "text": "...",
                        "page_number": 1,
                        "source": "doc.pdf",
                        "chunk_index": 0
                    }
                ]

    Returns:
        tuple:
            - texts: List of chunk texts
                     ["chunk1 text", "chunk2 text", ...]

            - metadatas: List of metadata dictionaries
                         [
                             {
                                 "page_number": "1",
                                 "source": "doc.pdf",
                                 "chunk_index": "0"
                             }
                         ]
    """

    texts = []
    metadatas = []

    for chunk in chunks:

        # Extract only the chunk text
        texts.append(chunk["text"])

        # Store metadata separately
        # ChromaDB expects metadata values as strings
        metadatas.append({
            "page_number": str(chunk["page_number"]),
            "source": chunk["source"],
            "chunk_index": str(chunk["chunk_index"])
        })

    return texts, metadatas

import logging
import threading
import time

from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer

from backend.app.config import EMBEDDING_MODEL

logger = logging.getLogger(__name__)


# ---------------------------------------------
# Local embedding model (runs on our own CPU)
# ---------------------------------------------
class LocalEmbeddings(Embeddings):
    """Wraps a sentence-transformers model with the two methods LangChain expects."""

    def __init__(self, model_name: str):
        self.model = SentenceTransformer(model_name, device="cpu")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Turn many chunk texts into vectors (one vector per text)."""
        if not texts:
            return []
        return self.model.encode(texts, batch_size=32, show_progress_bar=False).tolist()

    def embed_query(self, text: str) -> list[float]:
        """Turn one question into a vector."""
        return self.model.encode(text, show_progress_bar=False).tolist()


# ---------------------------------------------
# Load the model only once
# ---------------------------------------------
_model = None
_model_lock = threading.Lock()


def get_embedding_model() -> LocalEmbeddings:
    """
    Return the shared embedding model, loading it on first use.
    The lock makes sure two requests arriving together do not load it twice.
    Call this once at server start-up so the first user does not wait.
    """
    global _model

    if _model is None:
        with _model_lock:
            if _model is None:   # check again: another request may have loaded it while we waited
                logger.info(f"Loading embedding model '{EMBEDDING_MODEL}' ...")
                started = time.time()
                _model = LocalEmbeddings(EMBEDDING_MODEL)
                logger.info(f"Embedding model ready in {time.time() - started:.1f}s")

    return _model


# ---------------------------------------------
# Prepare chunk texts and metadata for storing
# ---------------------------------------------
def embed_chunks(chunks: list[dict]) -> tuple[list[str], list[dict]]:
    """
    Split chunks into two parallel lists: the texts, and their metadata.
    (The vectors themselves are created later, in vector_store.store_chunks.)

    chunks: output of chunking.create_chunks(), for example
            {"text": "...", "page_number": 1, "source": "doc.pdf", "chunk_index": 0}
    """
    texts = []
    metadatas = []

    for chunk in chunks:
        texts.append(chunk["text"])

        # ChromaDB metadata values are stored as strings here
        metadatas.append({
            "page_number": str(chunk["page_number"]),
            "source": chunk["source"],
            "chunk_index": str(chunk["chunk_index"]),
        })

    return texts, metadatas 
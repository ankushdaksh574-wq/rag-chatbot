"""Read only the synthetic volumes after this project's serving process stops."""
import os
import sys
from pathlib import Path

import chromadb
from backend.app.services import vector_store

name, other = sys.argv[1:]
assert os.environ["TEST_ENVIRONMENT"] == "isolated"
allowance = {"Aurora": 24, "Boreal": 18}[name]
fact = f"{name} employees receive {allowance} days of annual leave."
documents = Path(os.environ["DOCUMENTS_PATH"])
assert (documents / (name + ".pdf")).is_file()
assert not (documents / (other + ".pdf")).exists()
client = chromadb.PersistentClient(path=os.environ["CHROMA_DB_PATH"])
assert {c.name for c in client.list_collections()} == {name}
collection = client.get_collection(name)
assert collection.count() >= 2
assert fact in collection.get()["documents"]
vector_store.RERANKER_MODEL = "/opt/test-models/reranker"
hits = vector_store.search_chunks("How many days of annual leave?", name, top_k=1)
assert hits[0]["text"] == fact and hits[0]["page_number"] == "1"
assert "rerank_score" in hits[0], "Cross-Encoder fell back to distance order"
print("Verified stored PDF, independent Chroma count, top passage, original page and real rerank.")

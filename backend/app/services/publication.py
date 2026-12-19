"""Serialize access to the shared local index and recover interrupted switches."""
import json
import os
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path

from backend.app.config import DOCUMENTS_PATH

ROOT = Path(DOCUMENTS_PATH)
JOURNAL = ROOT / ".publication.json"
PENDING = ROOT / ".incoming"


@contextmanager
def locked_index():
    ROOT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(ROOT / ".publication.sqlite", timeout=120)) as db:
        db.execute("BEGIN IMMEDIATE")
        if JOURNAL.exists():
            recover()
        yield


def recover():
    from backend.app.services.vector_store import delete_collection, get_collection_source, get_collection

    name, stage, backup = json.loads(JOURNAL.read_text())
    # The atomic PDF rename is the commit point. Until then restore the old index.
    if PENDING.exists():
        if backup and get_collection_source(backup):
            delete_collection(name)
            get_collection(backup).modify(name=name)
        elif not backup:
            delete_collection(name)
        delete_collection(stage)
    elif backup:
        delete_collection(backup)
    JOURNAL.unlink()
    PENDING.unlink(missing_ok=True)

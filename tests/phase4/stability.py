import os
from pathlib import Path
from unittest.mock import patch

import pytest


from tests.utils.api import validate, UPLOAD


def test_private_error(api_client, monkeypatch):
    from backend.app.routes import summary

    def fail(**kwargs):
        raise ValueError("synthetic-internal-marker")

    monkeypatch.setattr(summary, "retrieve_chunks", fail)
    response = api_client.post("/api/summary", {"filename": "Fake.pdf", "collection_name": "Fake"})
    validate(response, 500, {"detail": str})
    assert "synthetic-internal-marker" not in response.text


@pytest.mark.parametrize("boundary", ["old", "new", "file"])
def test_interruption(api_client, synthetic_documents, boundary):
    from backend.app.routes import upload
    from backend.app.services import vector_store as store
    from backend.app.services.pdf_loader import load_pdf

    class Interrupted(BaseException):
        pass

    name = "Switch_" + boundary
    pdf = synthetic_documents["Aurora.pdf"].with_name(name + ".pdf")
    pdf.write_bytes(synthetic_documents["Aurora.pdf"].read_bytes())
    validate(api_client.upload(pdf), 200, UPLOAD)
    pdf.write_bytes(synthetic_documents["Boreal.pdf"].read_bytes())
    collection_type = type(store.get_collection(name))
    modify = collection_type.modify
    replace = os.replace

    def interrupt_index(self, **kwargs):
        modify(self, **kwargs)
        dest = kwargs["name"]
        if (boundary == "old" and dest.startswith("backup_")) or (boundary == "new" and dest == name):
            raise Interrupted()

    def interrupt_file(src, dest):
        replace(src, dest)
        if boundary == "file" and Path(dest).name == pdf.name:
            raise Interrupted()

    with patch.object(collection_type, "modify", interrupt_index), patch.object(os, "replace", interrupt_file):
        with pytest.raises(Interrupted):
            staged = Path(upload.DOCUMENTS_PATH) / "test-staging"
            staged.mkdir(exist_ok=True)
            candidate = staged / pdf.name
            candidate.write_bytes(pdf.read_bytes())
            upload.publish_index(str(candidate), name, pdf.name, ["Boreal replacement text with 18 days."],
                                 [{"source": pdf.name, "page_number": "1"}])
    hits = store.search_chunks("annual leave", name, top_k=1)
    saved = load_pdf(str(Path(upload.DOCUMENTS_PATH) / pdf.name))
    assert hits and saved
    expected = "18 days" if boundary == "file" else "24 days"
    assert expected in hits[0]["text"] and expected in saved[0]["text"]


def test_worker_lock():
    import subprocess
    import sys
    from backend.app.services.publication import locked_index

    probe = """
import sqlite3
from backend.app.services.publication import ROOT
db = sqlite3.connect(ROOT / '.publication.sqlite', timeout=0)
try:
    db.execute('BEGIN IMMEDIATE')
except sqlite3.OperationalError as error:
    assert error.sqlite_errorcode == sqlite3.SQLITE_BUSY
    print('busy')
else:
    print('entered')
"""
    def try_writer():
        return subprocess.check_output([sys.executable, "-c", probe], text=True).strip()

    with locked_index():
        assert try_writer() == "busy"
    assert try_writer() == "entered"


def test_colliding_uploads(api_client, synthetic_documents):
    from concurrent.futures import ThreadPoolExecutor
    from backend.app.services.vector_store import get_collection_source

    files = []
    for source, name in [("Aurora.pdf", "Shared name.pdf"), ("Boreal.pdf", "Shared_name.pdf")]:
        path = synthetic_documents[source].with_name(name)
        path.write_bytes(synthetic_documents[source].read_bytes())
        files.append(path)
    with ThreadPoolExecutor(2) as pool:
        statuses = [r.status_code for r in pool.map(api_client.upload, files)]
    assert sorted(statuses) == [200, 409]
    assert get_collection_source("Shared_name") == files[statuses.index(200)].name

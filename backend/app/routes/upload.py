import logging
import os
import re
import json
from backend.app.services.publication import JOURNAL, PENDING, locked_index, recover
import time
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, HTTPException

from backend.app.config import DOCUMENTS_PATH
from backend.app.services.pdf_loader import PDFError, save_pdf, load_pdf
from backend.app.services.chunking import create_chunks
from backend.app.services.embeddings import embed_chunks
from backend.app.services.vector_store import (
    store_chunks,
    delete_collection,
    get_collection,
    get_collection_source,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Biggest PDF we accept. Also set the same limit in Nginx (client_max_body_size)
# so a huge file is rejected before it reaches Python.
MAX_UPLOAD_MB = 25
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

# =============================================
#   Collection Name Sanitizer
#   ChromaDB rules: 3-512 chars, only [a-zA-Z0-9._-],
#   must start and end with [a-zA-Z0-9]
#   "report_76_(1).pdf" -> "report_76_1"
#   "AI Study Notes.pdf" -> "AI_Study_Notes"
# =============================================
def sanitize_collection_name(filename: str) -> str:
    name = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    name = re.sub(r"[^a-zA-Z0-9._-]", "_", name)        # invalid chars -> underscore
    name = re.sub(r"^[^a-zA-Z0-9]+", "", name)          # strip leading symbols
    name = re.sub(r"[^a-zA-Z0-9]+$", "", name)          # strip trailing symbols
    name = re.sub(r"[._-]{2,}", "_", name)              # collapse consecutive symbols

    if not name:
        return "document"            # file name had no usable characters, e.g. ".pdf"
    if len(name) < 3:
        name = name + "_doc"         # "ab" -> "ab_doc" (names need 3+ characters)

    return name[:512].rstrip("._-")  # cutting at 512 must not leave a symbol at the end


def publish_index(file_path, collection_name, existing_file, texts, metadatas):
    """Keep the previous index available until the replacement is ready."""
    destination = os.path.join(DOCUMENTS_PATH, os.path.basename(file_path))
    staging = "stage_" + uuid4().hex
    backup = "backup_" + uuid4().hex if existing_file else None
    try:
        stored = store_chunks(texts=texts, metadatas=metadatas, collection_name=staging)
        incoming = get_collection(staging)
        if incoming.count() != len(texts):
            raise RuntimeError("Incomplete PDF index")
        os.replace(file_path, PENDING)
        temporary = JOURNAL.with_suffix(".tmp")
        temporary.write_text(json.dumps([collection_name, staging, backup]))
        os.replace(temporary, JOURNAL)
        if backup:
            get_collection(collection_name).modify(name=backup)
        incoming.modify(name=collection_name)
        os.replace(PENDING, destination)
    except Exception:
        if JOURNAL.exists():
            recover()
        else:
            delete_collection(staging)
        raise
    recover()
    return stored


# =============================================
#   PDF Upload Endpoint
#   POST /api/upload
#
#   This is a normal "def" (not "async def") on purpose: FastAPI runs it in a
#   worker thread, so reading the PDF and creating embeddings does not freeze
#   the whole server for other users.
# =============================================
@router.post("/upload")
def upload_pdf(file: UploadFile = File(...)):
    started = time.time()

    # ── Step 1: Validate file type and size ──────────────
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    too_big = HTTPException(
        status_code=413,
        detail=f"File is too large. Maximum size is {MAX_UPLOAD_MB} MB.",
    )
    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise too_big

    # Read one byte more than the limit, so a bigger file is noticed without loading all of it
    file_bytes = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise too_big
    if not file_bytes:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        os.makedirs(DOCUMENTS_PATH, exist_ok=True)
        with locked_index(), TemporaryDirectory(dir=DOCUMENTS_PATH) as directory:
            file_path = save_pdf(file_bytes, filename, directory)
            saved_name = os.path.basename(file_path)
            collection_name = sanitize_collection_name(saved_name)
            existing_file = get_collection_source(collection_name)
            if existing_file and existing_file != saved_name:
                raise HTTPException(
                    status_code=409,
                    detail=f"'{saved_name}' clashes with the already uploaded '{existing_file}'. Please rename the file.",
                )

            pages = load_pdf(file_path)
            if not pages:
                raise HTTPException(
                    status_code=400,
                    detail="PDF is empty or text could not be extracted (scanned PDFs need OCR).",
                )

            # ── Step 5: Split pages into chunks ───────────
            chunks = create_chunks(pages)
            if not chunks:
                raise HTTPException(status_code=400, detail="No readable text found in this PDF.")

            # ── Step 6: Prepare texts and metadata ────────
            texts, metadatas = embed_chunks(chunks)

            # ── Step 7: Store in ChromaDB ─────────────────
            stored = publish_index(file_path, collection_name, existing_file, texts, metadatas)

        logger.info(
            f"Indexed '{saved_name}': {len(pages)} pages, {stored} chunks "
            f"in {time.time() - started:.1f}s"
        )

        # ── Step 8: Return success response ───────────────
        return {
            "message": f"'{saved_name}' uploaded and indexed successfully!",
            "filename": saved_name,
            "collection_name": collection_name,
            "total_pages": len(pages),
            "total_chunks": stored,
        }

    except HTTPException:
        raise
    except PDFError as error:
        # Not a usable PDF (fake, corrupted, password protected). The message is safe to show.
        raise HTTPException(status_code=400, detail=str(error))
    except Exception:
        # Real server error: keep the details in the log, not in the response
        logger.exception(f"Upload failed for '{filename}'")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while processing the PDF. Please try again.",
        ) 
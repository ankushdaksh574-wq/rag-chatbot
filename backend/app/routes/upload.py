import logging
import os
import re
import threading
import time

from fastapi import APIRouter, UploadFile, File, HTTPException

from backend.app.services.pdf_loader import PDFError, save_pdf, load_pdf
from backend.app.services.chunking import create_chunks
from backend.app.services.embeddings import embed_chunks
from backend.app.services.vector_store import (
    store_chunks,
    delete_collection,
    get_collection_source,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Biggest PDF we accept. Also set the same limit in Nginx (client_max_body_size)
# so a huge file is rejected before it reaches Python.
MAX_UPLOAD_MB = 25
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

# Only one PDF is indexed at a time. Embedding is heavy on the CPU, and two
# uploads at once would slow each other down and write to ChromaDB together.
_index_lock = threading.Lock()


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


def remove_file(file_path: str | None) -> None:
    """Delete a saved PDF after a failed upload, so no broken files are left behind."""
    if file_path and os.path.exists(file_path):
        os.remove(file_path)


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

    file_path = None
    try:
        # ── Step 2: Save the PDF to disk ──────────────────
        file_path = save_pdf(file_bytes, filename)
        saved_name = os.path.basename(file_path)

        # ── Step 3: Make a collection name from the file name ──
        collection_name = sanitize_collection_name(saved_name)

        # Two different files can end up with the same collection name,
        # for example "my doc.pdf" and "my_doc.pdf". Refuse instead of mixing them.
        existing_file = get_collection_source(collection_name)
        if existing_file and existing_file != saved_name:
            raise HTTPException(
                status_code=409,
                detail=f"'{saved_name}' clashes with the already uploaded '{existing_file}'. Please rename the file.",
            )

        with _index_lock:
            # ── Step 4: Extract text from the PDF ─────────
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
            # Delete the old version first, so a re-uploaded (changed) PDF
            # does not keep old chunks that no longer exist in the new file
            delete_collection(collection_name)
            stored = store_chunks(
                texts=texts,
                metadatas=metadatas,
                collection_name=collection_name,
            )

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
        remove_file(file_path)
        raise
    except PDFError as error:
        # Not a usable PDF (fake, corrupted, password protected). The message is safe to show.
        remove_file(file_path)
        raise HTTPException(status_code=400, detail=str(error))
    except Exception:
        # Real server error: keep the details in the log, not in the response
        remove_file(file_path)
        logger.exception(f"Upload failed for '{filename}'")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while processing the PDF. Please try again.",
        ) 
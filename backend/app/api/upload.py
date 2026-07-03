from fastapi import APIRouter, UploadFile, File, HTTPException
from backend.app.services.pdf_loader import save_pdf, load_pdf
from backend.app.services.chunking import create_chunks
from backend.app.services.vector_store import store_chunks

import re
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


# =============================================
#   PDF Upload Endpoint
# =============================================
@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
):
    # ── Step 1: Validate File Type ────────────────────────
    if not file.filename.endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    # ── Step 2: Auto Generate Collection Name ─────────────
    collection_name = file.filename.lower().replace(".pdf", "")
    collection_name = re.sub(r"[^a-z0-9_-]", "_", collection_name)
    collection_name = re.sub(r"_+", "_", collection_name).strip("_-")
    collection_name = collection_name[:50] if len(collection_name) > 50 else collection_name

    if len(collection_name) < 3:
        collection_name += "_doc"

    try:
        # ✅ Upload Request
        logger.info(
            f"📤 Upload request | File: {file.filename} | Collection: {collection_name}"
        )

        file_bytes = await file.read()

        file_path = save_pdf(file_bytes, file.filename)

        pages = load_pdf(file_path)

        if not pages:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty or text could not be extracted."
            )

        chunks = create_chunks(pages)

        texts = [chunk["text"] for chunk in chunks]

        metadatas = [
            {
                "source": chunk["source"],
                "page_number": str(chunk["page_number"]),
                "chunk_index": str(chunk["chunk_index"]),
            }
            for chunk in chunks
        ]

        stored = store_chunks(
            texts=texts,
            metadatas=metadatas,
            collection_name=collection_name,
        )

        # ✅ Upload Success
        logger.info(
            f"✅ PDF uploaded | File: {file.filename} | "
            f"Pages: {len(pages)} | Chunks: {stored}"
        )

        return {
            "message": f"'{file.filename}' uploaded and indexed successfully!",
            "filename": file.filename,
            "collection_name": collection_name,
            "total_pages": len(pages),
            "total_chunks": stored,
        }

    except HTTPException:
        raise

    except Exception as e:
        # ❌ Error
        logger.exception(
            f"❌ Upload failed | File: {file.filename} | Error: {e}"
        )

        raise HTTPException(
            status_code=500,
            detail=f"Error processing PDF: {str(e)}"
        )

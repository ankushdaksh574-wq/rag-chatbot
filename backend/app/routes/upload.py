import re
from fastapi import APIRouter, UploadFile, File, HTTPException
from backend.app.services.pdf_loader import save_pdf, load_pdf
from backend.app.services.chunking import create_chunks
from backend.app.services.vector_store import store_chunks

router = APIRouter()


# =============================================
#   Collection Name Sanitizer
#   ChromaDB rules: 3-512 chars, only [a-zA-Z0-9._-],
#   must start and end with [a-zA-Z0-9]
#   "report_76_(1).pdf" → "report_76__1"   ✅
#   "AI Study Notes.pdf" → "AI_Study_Notes" ✅
# =============================================
def sanitize_collection_name(filename: str) -> str:
    name = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    name = re.sub(r"[^a-zA-Z0-9._-]", "_", name)       # invalid chars → underscore
    name = re.sub(r"^[^a-zA-Z0-9]+", "", name)          # strip leading invalid
    name = re.sub(r"[^a-zA-Z0-9]+$", "", name)          # strip trailing invalid
    name = re.sub(r"[._-]{2,}", "_", name)               # collapse consecutive symbols
    if len(name) < 3:
        name = name + "_doc"
    return name[:512]


# =============================================
#   PDF Upload Endpoint
#   POST /upload
# =============================================
@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
):
    # ── Step 1: Validate File Type ────────────────────────
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    # ── Step 2: Auto Generate Collection Name ─────────────
    # OLD (broken): "report_76_(1).pdf" → "report_76_(1)" ❌
    # NEW (fixed):  "report_76_(1).pdf" → "report_76__1"  ✅
    collection_name = sanitize_collection_name(file.filename)

    try:
        # ── Step 3: Read File Bytes ────────────────────────
        file_bytes = await file.read()

        # ── Step 4: Save PDF to Disk ───────────────────────
        file_path = save_pdf(file_bytes, file.filename)

        # ── Step 5: Extract Text from PDF ─────────────────
        pages = load_pdf(file_path)

        if not pages:
            raise HTTPException(
                status_code=400,
                detail="PDF is empty or text could not be extracted."
            )

        # ── Step 6: Split Pages into Chunks ───────────────
        chunks = create_chunks(pages)

        # ── Step 7: Prepare Texts and Metadata ────────────
        texts     = [chunk["text"] for chunk in chunks]
        metadatas = [
            {
                "source"      : chunk["source"],
                "page_number" : str(chunk["page_number"]),
                "chunk_index" : str(chunk["chunk_index"]),
            }
            for chunk in chunks
        ]

        # ── Step 8: Store in ChromaDB ──────────────────────
        stored = store_chunks(
            texts           = texts,
            metadatas       = metadatas,
            collection_name = collection_name
        )

        # ── Step 9: Return Success Response ───────────────
        return {
            "message"         : f"'{file.filename}' uploaded and indexed successfully!",
            "filename"        : file.filename,
            "collection_name" : collection_name,
            "total_pages"     : len(pages),
            "total_chunks"    : stored,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing PDF: {str(e)}"
        )

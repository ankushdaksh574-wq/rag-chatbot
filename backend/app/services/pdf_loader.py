import os
from pypdf import PdfReader
from backend.app.config import DOCUMENTS_PATH


# Persist uploaded PDF files for downstream processing
def save_pdf(file_bytes: bytes, filename: str) -> str:
    
    os.makedirs(DOCUMENTS_PATH, exist_ok=True)

    file_path = os.path.join(DOCUMENTS_PATH, filename)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return file_path


# Extract page-level content and metadata from PDF documents
def load_pdf(file_path: str) -> list[dict]:

    reader = PdfReader(file_path)

    filename = os.path.basename(file_path)

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text()

        # Ignore empty pages to avoid unnecessary indexing
        if not text or not text.strip():
            continue

        pages.append(
            {
                "text": text.strip(),
                "page_number": page_number,
                "source": filename,
            }
        )

    # Return normalized document structure for downstream processing
    return pages

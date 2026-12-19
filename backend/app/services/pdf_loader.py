import logging
import os

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.app.config import DOCUMENTS_PATH

logger = logging.getLogger(__name__)


class PDFError(ValueError):
    """Raised when an uploaded file is not a usable PDF (the message is safe to show to the user)."""


# ---------------------------------------------
# Save the uploaded PDF on disk
# ---------------------------------------------
def save_pdf(file_bytes: bytes, filename: str, directory: str = DOCUMENTS_PATH) -> str:
    """Save the uploaded PDF in the documents folder and return its path."""

    # basename drops any folder part, so "../../x.pdf" becomes just "x.pdf"
    safe_name = os.path.basename(filename)
    if not safe_name:
        raise PDFError("Invalid file name.")

    # A real PDF contains "%PDF-" near the start of the file
    if b"%PDF-" not in file_bytes[:1024]:
        raise PDFError("This file is not a valid PDF.")

    os.makedirs(directory, exist_ok=True)
    file_path = os.path.join(directory, safe_name)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return file_path


# ---------------------------------------------
# Read the text of every page
# ---------------------------------------------
def load_pdf(file_path: str) -> list[dict]:
    """Return one dict per page that has text: {text, page_number, source}."""

    filename = os.path.basename(file_path)

    try:
        reader = PdfReader(file_path)

        # Many "encrypted" PDFs still open with an empty password
        if reader.is_encrypted and not reader.decrypt(""):
            raise PDFError("This PDF is password protected.")

        pages_in_pdf = list(reader.pages)

    except PdfReadError as error:
        raise PDFError("This PDF is corrupted or cannot be read.") from error

    pages = []

    for page_number, page in enumerate(pages_in_pdf, start=1):

        # One bad page should not fail the whole upload 
        try:
            text = page.extract_text()
        except Exception as error:
            logger.warning(f"Skipping page {page_number} of {filename}: {error}")
            continue

        # Skip empty pages (scanned pages without text also end up here)
        if not text or not text.strip():
            continue

        pages.append({
            "text": text.strip(),
            "page_number": page_number,
            "source": filename,
        })

    logger.info(f"{filename}: text found on {len(pages)} of {len(pages_in_pdf)} pages")
    return pages 
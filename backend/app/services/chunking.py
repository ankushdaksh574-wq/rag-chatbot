import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.app.config import CHUNK_SIZE, CHUNK_OVERLAP

# Chunks shorter than this are usually page numbers, headers or footers
MIN_CHUNK_LENGTH = 30


# ---------------------------------------------
# Text splitter setup
# ---------------------------------------------
def get_text_splitter() -> RecursiveCharacterTextSplitter:
    """Splitter that prefers to cut at paragraph, line, sentence, then word ends."""
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=[
            "\n\n",   # paragraph
            "\n",     # line
            ". ",     # sentence
            " ",      # word
            "",       # single character (last resort)
        ],
        keep_separator="end",   # keep the full stop at the END of a sentence, not the start of the next
    )


# ---------------------------------------------
# Clean the text of one page
# ---------------------------------------------
def clean_page_text(text: str) -> str:
    """
    PDFs break lines in the middle of sentences. Join those single line breaks
    into spaces so chunks end at real sentence ends. Blank lines (paragraph
    breaks) are kept.
    """
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


# ---------------------------------------------
# Pages -> chunks
# ---------------------------------------------
def create_chunks(pages: list[dict]) -> list[dict]:
    """
    Split every page into chunks. A chunk never crosses a page, so each one
    keeps an exact page number for the sources shown to the user.
    """
    splitter = get_text_splitter()

    all_chunks = []
    chunk_index = 0

    for page in pages:
        cleaned_text = clean_page_text(page["text"])

        for chunk_text in splitter.split_text(cleaned_text):

            # Skip tiny leftovers such as "12" or "Confidential"
            if len(chunk_text.strip()) < MIN_CHUNK_LENGTH:
                continue

            all_chunks.append({
                "text": chunk_text.strip(),
                "page_number": page["page_number"],
                "source": page["source"],
                "chunk_index": chunk_index,
            })
            chunk_index += 1

    return all_chunks 
from langchain_text_splitters import RecursiveCharacterTextSplitter
from backend.app.config import CHUNK_SIZE, CHUNK_OVERLAP


# Create and configure the text splitter for document chunking
def get_text_splitter() -> RecursiveCharacterTextSplitter: 
   

    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, 
        chunk_overlap=CHUNK_OVERLAP,
        separators=[
            "\n\n",   # Paragraph boundary
            "\n",     # Line boundary
            ". ",     # Sentence boundary
            " ",      # Word boundary
            ""        # Character boundary (fallback) 
        ]
    )

# Transform document pages into embedding-ready chunks
def create_chunks(pages: list[dict]) -> list[dict]:
   

    splitter = get_text_splitter() 

    all_chunks = []

    chunk_index = 0

    # Process each document page individually
    for page in pages:

        # Split page content into smaller chunks
        chunks = splitter.split_text(
            page["text"]
        )

        # Preserve metadata for each generated chunk
        for chunk_text in chunks:

            all_chunks.append(
                {
                    "text": chunk_text,
                    "page_number": page["page_number"],
                    "source": page["source"],
                    "chunk_index": chunk_index,
                }
            )

            chunk_index += 1

    return all_chunks 

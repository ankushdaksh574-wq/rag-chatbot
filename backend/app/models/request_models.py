from pydantic import BaseModel


# ═══════════════════════════════════════════
#   Chat Request Model (Single PDF)
#   Used when a user submits a question for ONE document
# ═══════════════════════════════════════════
class ChatRequest(BaseModel):
    question: str                          # User's question
    collection_name: str = "default"       # Target document collection for retrieval


# ═══════════════════════════════════════════
#   Multi-PDF Chat Request Model (NEW)
#   Used when a user wants to search across MULTIPLE documents at once
# ═══════════════════════════════════════════
class MultiChatRequest(BaseModel):
    question: str                          # User's question
    collection_names: list[str]            # List of document collections to search together


# ═══════════════════════════════════════════
#   Chat Response Model
#   Defines the API response structure
# ═══════════════════════════════════════════
class ChatResponse(BaseModel):
    answer: str                            # Generated answer from the LLM
    sources: list[str] = []                # Source chunks used to generate the answer


# ═══════════════════════════════════════════
#   Upload Response Model
#   Returned after successful PDF ingestion
# ═══════════════════════════════════════════
class UploadResponse(BaseModel):
    message: str                           # Success or error message
    filename: str                          # Uploaded PDF filename
    total_chunks: int                      # Number of chunks created from the document

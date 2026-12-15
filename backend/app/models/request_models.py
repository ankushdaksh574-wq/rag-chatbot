from pydantic import BaseModel, Field

MAX_QUESTION_LENGTH = 2000   # protects against huge prompts
MAX_DOCUMENTS = 10           # max PDFs searched together


# ═══════════════════════════════════════════
#   Chat Request (Single PDF)
# ═══════════════════════════════════════════
class ChatRequest(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_LENGTH)
    collection_name: str = "default"       # which PDF to search


# ═══════════════════════════════════════════
#   Chat Request (Multiple PDFs)
# ═══════════════════════════════════════════
class MultiChatRequest(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_LENGTH)
    collection_names: list[str] = Field(max_length=MAX_DOCUMENTS)   # PDFs to search together


# ═══════════════════════════════════════════
#   Chat Response
#   Matches what chat.py actually returns
# ═══════════════════════════════════════════
class Source(BaseModel):
    file: str                              # PDF file name
    page: str                              # page number
    preview: str                           # first 200 characters of the chunk
    score: float                           # rerank score (higher = more relevant)


class ChatResponse(BaseModel):
    question: str
    answer: str                            # answer from the LLM
    sources: list[Source] = []
    followup_questions: list[str] = []


# ═══════════════════════════════════════════
#   Upload Response
# ═══════════════════════════════════════════
class UploadResponse(BaseModel):
    message: str
    filename: str
    total_chunks: int                      # number of chunks created from the PDF
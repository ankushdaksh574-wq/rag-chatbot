import os

from dotenv import load_dotenv

# Read the .env file (if there is one)
load_dotenv()


# =============================================
#   API Keys
# =============================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY")


# =============================================
#   Models
# =============================================
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

# Reasoning models (gpt-oss) also spend tokens on thinking, so keep this generous
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", 2048))

# "low", "medium" or "high". Leave empty for models without reasoning (e.g. llama).
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "").strip().lower()


# =============================================
#   Paths
# =============================================
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./chroma_db")
DOCUMENTS_PATH = os.getenv("DOCUMENTS_PATH", "./documents")


# =============================================
#   Chunking Settings
#   Same defaults as .env.example and README, so the app
#   behaves the same even when .env is missing
# =============================================
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 800))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 200))


# =============================================
#   Validation - stop at start-up with a clear message
# =============================================
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is missing. Add it to the .env file.")

if LLM_MAX_TOKENS <= 0:
    raise ValueError(f"LLM_MAX_TOKENS must be greater than 0 (got {LLM_MAX_TOKENS}).")

if LLM_REASONING_EFFORT not in ("", "low", "medium", "high"):
    raise ValueError(f"LLM_REASONING_EFFORT must be low, medium, high or empty (got '{LLM_REASONING_EFFORT}').")

if CHUNK_SIZE <= 0:
    raise ValueError(f"CHUNK_SIZE must be greater than 0 (got {CHUNK_SIZE}).")

if CHUNK_OVERLAP < 0 or CHUNK_OVERLAP >= CHUNK_SIZE:
    raise ValueError(
        f"CHUNK_OVERLAP must be 0 or more and smaller than CHUNK_SIZE "
        f"(got overlap={CHUNK_OVERLAP}, size={CHUNK_SIZE})."
    )
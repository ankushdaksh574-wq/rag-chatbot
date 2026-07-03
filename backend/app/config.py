from dotenv import load_dotenv
import os

# .env file lode
load_dotenv()

# =============================================
#   API Keys
# =============================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")

# =============================================
#   Models
# =============================================
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3-70b-8192")

# =============================================
#   Paths
# =============================================
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./chroma_db")
DOCUMENTS_PATH = os.getenv("DOCUMENTS_PATH", "./documents")

# =============================================
#   Chunking Settings
# =============================================
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 500))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 50))

# =============================================
#   Validation - Check key is here or not
# =============================================
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not .env file")

if not HUGGINGFACE_API_KEY:
    raise ValueError("HUGGINGFACE_API_KEY not this key is .env file")

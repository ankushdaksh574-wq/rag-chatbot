import logging
import os

from dotenv import load_dotenv

load_dotenv()  # so LOG_LEVEL from .env is available here

# Change the level without touching code: LOG_LEVEL=DEBUG in .env
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

logging.basicConfig(
    level=LOG_LEVEL,
    format=LOG_FORMAT,
    datefmt=DATE_FORMAT,
    force=True,  # replace handlers added by any library that logged earlier
)

# Hide noisy third-party logs (only warnings and errors are shown).
# A name that does not exist is harmless.
NOISY_LOGGERS = [
    "httpx", "httpcore", "httpx2", "httpcore2", "urllib3",
    "huggingface_hub", "transformers", "chromadb",
    "uvicorn.access",  # requests are logged by our own middleware in main.py
]

for name in NOISY_LOGGERS:
    logging.getLogger(name).setLevel(logging.WARNING)
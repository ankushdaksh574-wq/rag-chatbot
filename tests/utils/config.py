import math
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


def flag(name, default=False):
    value = os.getenv(name, str(default)).lower()
    if value not in {"true", "false"}:
        raise ValueError(f"{name} must be true or false")
    return value == "true"


def origin(name):
    value = os.getenv(name, "").rstrip("/")
    if value:
        parts = urlsplit(value)
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment or parts.path):
            raise ValueError(f"{name} must be a plain HTTP origin")
        _ = parts.port
    return value


@dataclass(frozen=True)
class Settings:
    environment: str
    backend: str
    frontend: str
    timeout: float
    artifacts: Path
    headless: bool
    live_llm: bool
    performance: bool

    def require(self, url):
        if self.environment != "isolated" or not url:
            raise ValueError("Set TEST_ENVIRONMENT=isolated and the isolated service URL")
        return url


def settings():
    timeout = float(os.getenv("TEST_REQUEST_TIMEOUT", "10"))
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("TEST_REQUEST_TIMEOUT must be finite and positive")
    root = Path(__file__).resolve().parents[2]
    directory = (root / os.getenv("TEST_ARTIFACT_DIR", "tests/reports")).resolve()
    if not directory.is_relative_to(root / "tests" / "reports"):
        raise ValueError("Choose an artifact directory inside tests/reports")
    return Settings(os.getenv("TEST_ENVIRONMENT", ""), origin("TEST_BACKEND_URL"),
                    origin("TEST_FRONTEND_URL"), timeout, directory, flag("TEST_HEADLESS", True),
                    flag("TEST_LIVE_LLM"), flag("TEST_PERFORMANCE"))

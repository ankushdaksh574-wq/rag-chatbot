import logging
import requests

LOG = logging.getLogger(__name__)

POST_PATHS = {"/api/upload", "/api/chat", "/api/chat-multi", "/api/summary"}


class ApiClient:
    def __init__(self, config, session, upload_root=None):
        self.origin = config.require(config.backend)
        self.timeout = config.timeout
        self.session = session
        self.session.trust_env = False
        self.upload_root = upload_root.resolve() if upload_root else None

    # Common method for all API requests
    def _request(self, method, path, **kwargs):
        try:
            response = self.session.request(
                method, self.origin + path, timeout=self.timeout,
                allow_redirects=False, **kwargs
            )
        except requests.RequestException as error:
            raise RuntimeError(f"{method} {path} failed ({type(error).__name__})") from None

        LOG.info("%s %s -> %d in %.3fs", method, path,
                 response.status_code, response.elapsed.total_seconds())
        return response

    def get(self, headers=None):
        return self._request("GET", "/", headers=headers)

    def post(self, path, payload, headers=None):
        if path not in POST_PATHS - {"/api/upload"}:
            raise ValueError("Unknown JSON endpoint")

        return self._request("POST", path, json=payload, headers=headers)

    # Allow uploads only from the temporary test directory
    def upload(self, path, headers=None):
        if self.upload_root is None or not path.resolve().is_relative_to(self.upload_root):
            raise ValueError("Only files from the temporary fixture directory may be uploaded")

        with path.open("rb") as file:
            files = {"file": (path.name, file, "application/pdf")}
            return self._request("POST", "/api/upload", files=files, headers=headers)


# Validate response status, content type, response time and schema
def validate(response, status, schema, *, max_seconds=None):
    if response.status_code != status:
        raise AssertionError(f"Expected HTTP {status}, received {response.status_code}")

    content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()

    if content_type != "application/json":
        raise AssertionError("Expected application/json")

    if max_seconds is not None and response.elapsed.total_seconds() > max_seconds:
        raise AssertionError("Response exceeded time budget")

    try:
        data = response.json()
    except ValueError:
        raise AssertionError("Invalid JSON response") from None

    check_fields(data, schema, "response")
    return data


# Validate nested JSON fields and data types
def check_fields(value, schema, path):
    if isinstance(schema, dict):
        if not isinstance(value, dict):
            raise AssertionError(f"{path} must be an object")

        for key, field in schema.items():
            if key not in value:
                raise AssertionError(f"Missing {path}.{key}")

            check_fields(value[key], field, f"{path}.{key}")

    elif isinstance(schema, list):
        if not isinstance(value, list):
            raise AssertionError(f"{path} must be an array")

        for item in value:
            check_fields(item, schema[0], path + "[]")

    elif schema is float and type(value) in (int, float):
        return

    elif type(value) is not schema:
        raise AssertionError(f"Unexpected type at {path}")


# Expected API response schemas
HEALTH = {"status": str, "docs": str}

UPLOAD = {"message": str, "filename": str, "collection_name": str,
          "total_pages": int, "total_chunks": int}

CHAT = {"question": str, "answer": str, "followup_questions": [str],
        "sources": [{"file": str, "page": str, "preview": str, "score": float}]}

SUMMARY = {"tldr": str, "topics": [str], "entities": [str], "dates": [str],
           "difficulty": str, "doc_type": str, "language": str}
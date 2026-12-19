"""Run explicitly in the isolated runner with pytest tests/docker/readiness.py."""
import os
from urllib.parse import urljoin

import pytest
import requests
from playwright.sync_api import expect

from tests.e2e.pages.chat import ChatPage
from tests.utils.api import CHAT, HEALTH, UPLOAD, check_fields, validate
from tests.utils.documents import generate_documents

pytestmark = pytest.mark.smoke


def test_service_contracts(api_client, test_config):
    validate(api_client.get(), 200, HEALTH)
    with requests.Session() as client:
        client.trust_env = False
        schema = client.get(test_config.backend + "/openapi.json", timeout=test_config.timeout)
        schema.raise_for_status()
        assert set(schema.json()["paths"]) == {"/", "/api/upload", "/api/chat", "/api/chat-multi", "/api/summary"}
        index = client.get(test_config.frontend, timeout=test_config.timeout)
        index.raise_for_status()
        assert "text/html" in index.headers["Content-Type"]


def test_browser_upload_and_chat(isolated_page, api_client, test_config, tmp_path):
    name = os.environ["TEST_CASE_NAME"]
    allowance = {"Aurora": 24, "Boreal": 18}[name]
    filename = name + ".pdf"
    passage = f"{name} employees receive {allowance} days of annual leave."
    pages = [passage, f"{name} office hours are 9 AM to 6 PM. The probation period is six months."]
    pdf = generate_documents(tmp_path / "synthetic", {filename: pages})[filename]

    view = ChatPage(isolated_page)
    view.open(test_config)
    script = isolated_page.locator('script[type="module"][src]').first.get_attribute("src")
    asset = isolated_page.request.get(urljoin(test_config.frontend, script))
    assert asset.ok and "javascript" in asset.headers["content-type"]
    view.open_library()
    with isolated_page.expect_response(lambda r: r.url.endswith("/api/upload") and r.request.method == "POST",
                                       timeout=test_config.timeout * 1000) as upload:
        view.upload(pdf)
    assert upload.value.status == 200
    indexed = upload.value.json()
    check_fields(indexed, UPLOAD, "upload")
    assert (indexed["filename"], indexed["collection_name"], indexed["total_pages"]) == (filename, name, 2)
    assert indexed["total_chunks"] >= 2

    question = "How many days of annual leave do employees receive?"
    result = validate(api_client.post("/api/chat", {"collection_name": name, "question": question}), 200, CHAT)
    assert passage in result["answer"]
    assert any(s["file"] == filename and s["page"] == "1" and passage in s["preview"] for s in result["sources"])
    expect(view.summary).to_be_visible(timeout=test_config.timeout * 1000)

    other = os.environ["TEST_OTHER_NAME"]
    missing = validate(api_client.post("/api/chat", {"collection_name": other, "question": question}), 200, CHAT)
    assert missing["sources"] == [] and "No relevant information" in missing["answer"]

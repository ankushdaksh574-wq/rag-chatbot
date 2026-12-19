import pytest
from playwright.sync_api import expect

from tests.e2e.pages.chat import ChatPage

pytestmark = pytest.mark.e2e


@pytest.fixture
def chat(isolated_page, test_config):
    view = ChatPage(isolated_page)
    view.open(test_config)
    return view


@pytest.fixture
def uploaded(chat, synthetic_documents, test_config):
    chat.open_library()
    with chat.page.expect_request("**/api/upload") as upload:
        chat.upload(synthetic_documents["Aurora.pdf"])
    assert upload.value.url == test_config.frontend + "/api/upload"
    selected = chat.page.locator(".lib-item.active .lib-item-name")
    expect(selected).to_have_text("Aurora.pdf", timeout=test_config.timeout * 1000)
    chat.page.locator(".modal-close").click()
    return chat


@pytest.fixture
def answered(uploaded, references, test_config):
    ref = next(r for r in references if r["document"] == "Aurora.pdf" and r["page"] == 1)
    uploaded.summary.locator(".summary-close").click(timeout=test_config.timeout * 1000)
    uploaded.ask(ref["question"])
    expect(uploaded.page.locator(".bot-text").last).to_contain_text(
        ref["answer"], timeout=test_config.timeout * 1000)
    return uploaded, ref


def test_frontend(chat):
    expect(chat.question).to_be_visible()
    chat.open_library()
    expect(chat.upload_input).to_be_attached()


def test_upload(uploaded):
    expect(uploaded.page.locator(".bot-text")).to_contain_text("Aurora.pdf is ready.")
    expect(uploaded.question).to_be_enabled()


def test_answer(answered):
    view, ref = answered
    expect(view.page.locator(".user-bubble")).to_have_text(ref["question"])
    expect(view.page.locator(".bot-text").last).to_contain_text(ref["passage"])


def test_citation(answered):
    view, ref = answered
    expect(view.sources.locator(".source-name")).to_have_text(ref["document"])
    expect(view.sources.locator(".source-pg")).to_have_text("Page 1")
    view.sources.click()
    expect(view.page.locator(".source-quote")).to_contain_text(ref["passage"])


def test_summary(uploaded, test_config):
    card = uploaded.summary
    expect(card).to_be_visible(timeout=test_config.timeout * 1000)
    expect(card.locator(".summary-filename")).to_have_text("Aurora")
    expect(card.locator(".summary-tldr-text")).to_have_text("Synthetic document summary")
    expect(card.locator(".summary-doc-type")).to_contain_text("Report")

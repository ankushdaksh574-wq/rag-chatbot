from playwright.sync_api import expect


class ChatPage:
    def __init__(self, page):
        self.page = page
        self.question = page.get_by_role("textbox")
        self.library_button = page.get_by_title("Manage documents")
        self.upload_input = page.locator('input[type="file"]')
        self.summary = page.locator(".summary-card")
        self.history = page.locator(".sb-item")
        self.sources = page.locator(".source-head")

    def open(self, config):
        self.page.goto(config.require(config.frontend))
        expect(self.library_button).to_be_visible()

    def open_library(self):
        self.library_button.click()
        expect(self.page.locator(".modal")).to_be_visible()

    def upload(self, path):
        self.upload_input.set_input_files(path)

    def ask(self, question):
        self.question.fill(question)
        self.question.press("Enter")


import pytest
import requests
from playwright.sync_api import sync_playwright

from tests.utils.api import ApiClient
from tests.utils.config import settings
from tests.utils.documents import corpus, generate_documents


def pytest_collection_modifyitems(config, items):
    cfg = settings()
    enabled = {"live_llm": cfg.live_llm, "performance": cfg.performance}
    retained, excluded = [], []
    for item in items:
        target = excluded if any(item.get_closest_marker(m) and not on
                                 for m, on in enabled.items()) else retained
        target.append(item)
    if excluded:
        config.hook.pytest_deselected(items=excluded)
        items[:] = retained


@pytest.fixture(scope="session")
def test_config():
    return settings()


@pytest.fixture
def api_client(test_config, tmp_path):
    with requests.Session() as session:
        yield ApiClient(test_config, session, tmp_path)


@pytest.fixture
def synthetic_documents(tmp_path):
    return generate_documents(tmp_path / "documents")


@pytest.fixture
def references():
    return corpus()["references"]


@pytest.fixture
def artifact_path(test_config, tmp_path):
    from uuid import uuid4
    directory = test_config.artifacts / (tmp_path.name + "-" + uuid4().hex)
    directory.mkdir(parents=True)
    return directory


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    result = yield
    setattr(item, "report_" + call.when, result.get_result())


@pytest.fixture
def isolated_page(test_config, request, artifact_path):
    test_config.require(test_config.frontend)
    test_config.require(test_config.backend)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=test_config.headless)
        context = browser.new_context(service_workers="block")
        try:
            allowed = (test_config.frontend + "/", test_config.backend + "/")
            def route_request(route):
                url = route.request.url
                fallback = "http://localhost:8000/api/"
                if test_config.backend == "http://backend:8000" and url.startswith(fallback):
                    return route.continue_(url=test_config.backend + "/api/" + url[len(fallback):])
                if url.startswith(allowed):
                    return route.continue_()
                return route.abort()

            context.route("**/*", route_request)
            context.tracing.start(screenshots=True, snapshots=True)
            page = context.new_page()
            yield page
            failed = any(getattr(request.node, "report_" + stage, None)
                         and getattr(request.node, "report_" + stage).failed
                         for stage in ("setup", "call"))
            if failed:
                try:
                    page.screenshot(path=artifact_path / "failure.png")
                finally:
                    context.tracing.stop(path=artifact_path / "trace.zip")
            else:
                context.tracing.stop()
        finally:
            context.close()
            browser.close()

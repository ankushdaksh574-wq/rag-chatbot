import os
import threading
import time

import pytest


@pytest.fixture(scope="session", autouse=True)
def isolated_server():
    if os.getenv("TEST_ENVIRONMENT") != "isolated" or os.getenv("TEST_BACKEND_URL") != "http://127.0.0.1:8000":
        pytest.skip("Use tests/docker/phase4.py")
    import uvicorn
    from tests.docker.bootstrap import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 30
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "Backend failed to start"
            time.sleep(0.05)
        yield
    finally:
        server.should_exit = True
        thread.join(timeout=5)

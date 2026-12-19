"""Run with the Phase 3 images on the local Docker host."""
import os
import sys
from uuid import uuid4

from run import compose, resources

mandatory = "--mandatory" in sys.argv
suite = "mandatory" if mandatory else "phase72-regression"
extra = ["tests/phase4/deployment.py", "tests/phase4/pipeline.py"] if mandatory else []
project = f"rag-test-phase72-{uuid4().hex[:12]}-a"
env = dict(os.environ, TEST_FRONTEND_IMAGE="rag-ci-frontend:latest")
if any(resources(project, env).values()):
    raise RuntimeError("Project already exists")


def docker(*args):
    compose(project, env, "-f", "tests/docker/phase4.yml", *args, timeout=720)


try:
    # Populate the test dependency volume before starting the backend.
    docker("up", "-d", "--no-build", "runner")
    docker("up", "-d", "--no-build", "backend")
    docker("exec", "-T", "-e", f"EVALUATION_REPORT={suite}", "backend", "python", "-c",
           "import sys; sys.path.append('/test-packages'); import pytest; sys.exit(pytest.main())",
           "tests/phase4/test_grounding.py", "tests/phase4/stability.py", "tests/phase4/test_critical.py", *extra, "-q", "--tb=short",
           "-o", "cache_dir=/tmp/pytest-cache", f"--junitxml=/reports/{suite}.xml",
           f"--html=/reports/{suite}.html", "--self-contained-html")
finally:
    docker("down", "--volumes", "--timeout", "3")

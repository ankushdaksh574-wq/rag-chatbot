"""Run with the Phase 3 images on the local Docker host."""
import os
import subprocess
import argparse
from uuid import uuid4

from run import compose, resources

parser = argparse.ArgumentParser()
parser.add_argument("--report", choices=["phase72-after"], default="phase72-after")
report = parser.parse_args().report
project = f"rag-test-phase6-{uuid4().hex[:12]}-a"
env = dict(os.environ, TEST_FRONTEND_IMAGE="rag-ci-frontend:latest")
if any(resources(project, env).values()):
    raise RuntimeError("Project already exists")


def docker(*args):
    compose(project, env, "-f", "tests/docker/phase4.yml", *args, timeout=720)


try:
    # Populate the test dependency volume before starting the backend.
    docker("up", "-d", "--no-build", "runner")
    docker("up", "-d", "--no-build", "backend")
    docker("exec", "-T", "-e", f"EVALUATION_REPORT={report}", "backend", "python", "-c",
           "import sys; sys.path.append('/test-packages'); import pytest; sys.exit(pytest.main())",
           "tests/evaluation", "-q", "--tb=short",
           "-o", "cache_dir=/tmp/pytest-cache", f"--junitxml=/reports/{report}.xml",
           f"--html=/reports/{report}.html", "--self-contained-html")
except subprocess.CalledProcessError as error:
    raise SystemExit(error.returncode) from None
finally:
    docker("down", "--volumes", "--timeout", "3")

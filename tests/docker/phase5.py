"""Run the critical Chromium flows against a disposable Phase 3 stack."""
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from run import ROOT, compose, resources


def main(build):
    npm = "npm.cmd" if os.name == "nt" else "npm"
    subprocess.run([npm, "run", "build", "--", "--outDir", build], cwd=ROOT / "frontend", check=True,
                   env=dict(os.environ, VITE_API_URL="/api"))
    project = f"rag-test-phase5-{uuid4().hex[:12]}-a"
    env = dict(os.environ, TEST_FRONTEND_BUILD=build, TEST_FRONTEND_IMAGE="rag-ci-frontend:latest")
    if any(resources(project, env).values()):
        raise RuntimeError("Project already exists")

    def docker(*args, **kwargs):
        return compose(project, env, "-f", "tests/docker/phase5.yml", *args, **kwargs)

    try:
        docker("up", "-d", "--no-build", "--wait", "--wait-timeout", "150")
        return docker("exec", "-T", "runner", "python", "-m", "pytest",
                      "tests/e2e/test_phase5.py", "-q", "--tb=short",
                      "--html=tests/reports/phase5.html", "--self-contained-html",
                      "--junitxml=tests/reports/phase5.xml", *sys.argv[1:]).returncode
    except subprocess.CalledProcessError as error:
        return error.returncode
    finally:
        docker("down", "--volumes", "--timeout", "5")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as build:
        sys.exit(main(build))

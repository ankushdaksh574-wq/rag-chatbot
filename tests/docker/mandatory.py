"""Build and run the offline mandatory suites, locally or from a Jenkins checkout."""
import argparse
import os
import subprocess
import sys
from uuid import uuid4
from xml.etree import ElementTree as ET

from run import ROOT, command, compose

SUITES = {"foundation": 20, "mandatory": 55, "phase5": 5}
REPORTS = ROOT / "tests/reports"


def build(tag):
    for name, recipe, context, extra in [
        ("backend", "backend/Dockerfile.cpu", ".", []),
        ("frontend", "frontend/Dockerfile", "frontend", []),
        ("runner", "Dockerfile.test", ".", []),
        ("test-backend", "tests/docker/ci.Dockerfile", ".",
         ["--build-arg", f"APP_IMAGE=rag-ci-backend:{tag}"]),
    ]:
        command(["docker", "build", "-f", recipe, "-t", f"rag-ci-{name}:{tag}",
                 *extra, context], os.environ, timeout=1800)


def gate():
    for name, expected in SUITES.items():
        if not (REPORTS / f"{name}.html").stat().st_size:
            raise ValueError(f"Empty HTML report for {name}")
        suites = ET.parse(REPORTS / f"{name}.xml").getroot().findall("testsuite")
        cases = [case for suite in suites for case in suite.findall("testcase")]
        if (len(cases) != expected or sum(int(s.attrib["tests"]) for s in suites) != expected
                or any(int(s.attrib[k]) for s in suites for k in ("failures", "errors", "skipped"))
                or any(case.find(k) is not None for case in cases for k in ("failure", "error", "skipped"))):
            raise ValueError(f"{name}: expected {expected} passing tests")
        print(f"{name}: {expected} passed", flush=True)


def regress(tag, probe):
    REPORTS.mkdir(parents=True, exist_ok=True)
    for suite in SUITES:
        for ext in ("html", "xml"):
            (REPORTS / f"{suite}.{ext}").unlink(missing_ok=True)
    env = dict(os.environ, TEST_BACKEND_IMAGE=f"rag-ci-test-backend:{tag}",
               TEST_FRONTEND_IMAGE=f"rag-ci-frontend:{tag}", TEST_RUNNER_IMAGE=f"rag-ci-runner:{tag}")
    prefix = uuid4().hex[:12]
    failed = False
    for name, paths in [
        ("foundation", ["tests/unit/test_foundation.py"]),
        ("mandatory", ["tests/phase4/test_grounding.py", "tests/phase4/stability.py",
                       "tests/phase4/test_critical.py", "tests/phase4/deployment.py", "tests/phase4/pipeline.py"]),
        ("phase5", ["tests/e2e/test_phase5.py"]),
    ]:
        integration = name == "mandatory"
        project = f"rag-test-{name}-{prefix}-a"
        overrides = ["-f", "tests/docker/ci.yml"]
        if integration:
            overrides += ["-f", "tests/docker/ci-backend.yml"]

        def docker(*args):
            return compose(project, env, *overrides, *args, timeout=900)

        service = "backend" if integration else "runner"
        dest = "/reports" if integration else "/suite/tests/reports"
        pytest = ["python", "-m", "pytest"]
        try:
            docker("up", "-d", "--no-build", "runner")
            if integration:
                docker("up", "-d", "--no-build", "backend")
                pytest = ["python", "-c", "import sys; sys.path.append('/test-packages'); "
                          "import pytest; sys.exit(pytest.main())"]
            elif name == "phase5":
                docker("up", "-d", "--no-build", "--wait", "--wait-timeout", "150")
            elif probe:
                # Corrupt one citation only inside this disposable container.
                docker("exec", "-T", "-u", "0", service, "python", "-c",
                       "import json,pathlib; p=pathlib.Path('tests/test_data/policies.json'); "
                       "d=json.loads(p.read_text()); d['references'][0]['citation']['page']='999'; "
                       "p.write_text(json.dumps(d))")
            docker("exec", "-T", service, *pytest, *paths, "-q", "--tb=short", "-o", "cache_dir=/tmp/pytest-cache",
                   f"--junitxml={dest}/{name}.xml", f"--html={dest}/{name}.html", "--self-contained-html")
        except subprocess.SubprocessError as exc:
            print(exc, file=sys.stderr)
            failed = True
        finally:
            try:
                docker("cp", f"{service}:{dest}/.", str(REPORTS))
            except subprocess.SubprocessError as exc:
                print(exc, file=sys.stderr)
                failed = True
            finally:
                docker("down", "--volumes", "--timeout", "5")
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=["build", "test", "gate", "all"], default="all")
    parser.add_argument("--tag", default=os.getenv("CI_IMAGE_TAG", "local-" + uuid4().hex[:12]))
    parser.add_argument("--failure-probe", action="store_true")
    args = parser.parse_args()
    if args.action in {"all", "build"}:
        build(args.tag)
    status = regress(args.tag, args.failure_probe) if args.action in {"all", "test"} else 0
    if args.action in {"all", "gate"}:
        gate()
    return status


if __name__ == "__main__":
    sys.exit(main())
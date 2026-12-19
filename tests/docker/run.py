"""Run two independent Compose projects sequentially, then collect and clean up."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]


def command(args, env, **kwargs):
    return subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=kwargs.pop("timeout", 360),
                          **kwargs)


def resources(project, env):
    selected = ["--filter", "label=com.docker.compose.project=" + project]
    return {kind: set(command(["docker", kind, "ls", *flags, "-q", *selected], env,
                              capture_output=True, text=True).stdout.split())
            for kind, flags in (("container", ["-a"]), ("volume", []), ("network", []))}


def compose(project, env, *args, **kwargs):
    if not re.fullmatch(r"rag-test-[a-z0-9-]+-[a-f0-9]{12}-[ab]", project):
        raise ValueError("Invalid test project name")
    return command(["docker", "compose", "--env-file", ".env.test.example", "-p", project,
                    "-f", "docker-compose.test.yml", *args], env, **kwargs)


def run_pair(label):
    label = re.sub("[^a-z0-9]+", "-", label.lower()).strip("-")[:30] or "local"
    prefix = f"rag-test-{label}-{uuid4().hex[:12]}"
    started = []
    first_resources = {}
    status = 0
    try:
        for suffix, name, other in (("a", "Aurora", "Boreal"), ("b", "Boreal", "Aurora")):
            project = prefix + "-" + suffix
            env = dict(os.environ, TEST_CASE_NAME=name, TEST_OTHER_NAME=other)
            if any(resources(project, env).values()):
                raise RuntimeError("Generated name already in use")
            directory = ROOT / "tests" / "reports" / project
            directory.mkdir(parents=True)
            compose(project, env, "config", "--quiet")
            started.append((project, env, directory))
            compose(project, env, "up", "-d", "--wait", "--wait-timeout", "150")
            current = resources(project, env)
            assert len(current["volume"]) == 2 and len(current["network"]) == 1
            if first_resources:
                assert all(current[k].isdisjoint(first_resources[k]) for k in current)
            first_resources = current
            with (directory / "pytest.log").open("w", encoding="utf-8") as log:
                compose(project, env, "exec", "-T", "runner", "python", "-m", "pytest",
                        "tests/docker/readiness.py", "--junitxml=tests/reports/readiness.xml",
                        "--html=tests/reports/readiness.html", "--self-contained-html",
                        stdout=log, stderr=subprocess.STDOUT)
            # Verify persisted data in a fresh process without two model servers in memory.
            compose(project, env, "stop", "backend", "runner", "frontend")
            with (directory / "storage.log").open("w", encoding="utf-8") as log:
                compose(project, env, "run", "--rm", "--no-deps", "-T", "backend",
                        "python", "verify_store.py", name, other, stdout=log, stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as error:
        status = error.returncode
        print(f"Test operation failed with exit {status}", file=sys.stderr)
    finally:
        for project, env, directory in reversed(started):
            try:
                compose(project, env, "cp", "runner:/suite/tests/reports/.", str(directory))
            except subprocess.SubprocessError as error:
                print(f"Artifact collection failed for {project}: {error}", file=sys.stderr)
                status = status or 1
            finally:
                try:
                    compose(project, env, "down", "--volumes", "--timeout", "15")
                    if any(resources(project, env).values()):
                        raise RuntimeError("Project resources remained after cleanup")
                except (RuntimeError, subprocess.SubprocessError) as error:
                    print(error, file=sys.stderr)
                    status = status or 1
            print(directory, flush=True)
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default=os.getenv("BUILD_TAG", "local"))
    sys.exit(run_pair(parser.parse_args().label))

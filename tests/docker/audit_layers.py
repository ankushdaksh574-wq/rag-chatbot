"""Check every saved layer, including files removed by later layers. Print counts only."""
import argparse
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path, PurePosixPath


def audit(image):
    findings = Counter()
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["docker", "image", "save", image], stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as outer:
            manifest, = json.load(outer.extractfile("manifest.json"))
            config = json.load(outer.extractfile(manifest["Config"]))
            layers = manifest["Layers"]
            if not layers or len(layers) != len(config["rootfs"]["diff_ids"]):
                raise ValueError("Incomplete layer manifest")
            for layer in layers:
                with tarfile.open(fileobj=outer.extractfile(layer), mode="r|*") as contents:
                    for item in contents:
                        if item.isdir():
                            continue
                        path = PurePosixPath(item.name.lower())
                        name = path.name
                        if name == ".env" or name.startswith(".env.") or name in {
                            ".netrc", ".npmrc", "id_rsa", "id_ed25519", "credentials.json"
                        } or path.as_posix().endswith((".docker/config.json", ".aws/credentials")):
                            findings["credential filename"] += 1
                        if path.parts[:1] == ("app",) or path.parts[:4] == ("usr", "share", "nginx", "html"):
                            if set(path.parts) & {"documents", "chroma_db", ".git", "reports", "output"}:
                                findings["runtime data"] += 1
                            if path.suffix in {".db", ".sqlite", ".sqlite3", ".pdf", ".key", ".pem", ".log"}:
                                findings["private application file"] += 1
                            if item.isfile():
                                pattern = rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:ghp_|gsk_)[A-Za-z0-9]{24,}"
                                with contents.extractfile(item) as stream:
                                    tail = b""
                                    while chunk := stream.read(1024 * 1024):
                                        data = tail + chunk
                                        if re.search(pattern, data):
                                            findings["credential signature"] += 1
                                            break
                                        tail = data[-128:]
    print(f"{image}: {len(layers)} layers, findings {dict(findings)}", flush=True)
    return bool(findings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="+")
    parser.add_argument("--trivy", default="trivy")
    args = parser.parse_args()
    reports = Path(__file__).resolve().parents[2] / "tests/reports/security"
    reports.mkdir(parents=True, exist_ok=True)
    failed = False
    for image in args.images:
        name = re.sub(r"[^a-zA-Z0-9_.-]", "-", image)
        common = [args.trivy, "image", "--image-src", "docker", "--timeout", "15m",
                  "--no-progress", "--skip-db-update"]
        report = reports / (name + "-vuln.json")
        subprocess.run(common + ["--scanners", "vuln", "--format", "json",
                                 "--output", str(report), image], check=True)
        results = json.loads(report.read_text(encoding="utf-8"))["Results"]
        counts = Counter(v["Severity"] for result in results for v in result.get("Vulnerabilities", []))
        print(image, "vulnerabilities", dict(counts), flush=True)
        # Persist only finding counts. Raw secret matches may contain sensitive text.
        secrets = reports / (name + "-secrets.txt")
        fmt = "{{range .}}{{.Class}} {{len .Secrets}}{{println}}{{end}}"
        scan = subprocess.run(common + ["--scanners", "secret", "--image-config-scanners", "secret",
                                       "--exit-code", "42", "--format", "template", "--template", fmt,
                                       "--output", str(secrets), image])
        if scan.returncode not in (0, 42):
            scan.check_returncode()
        layers_failed = audit(image)
        failed |= layers_failed or scan.returncode == 42 or bool(counts["HIGH"] + counts["CRITICAL"])
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

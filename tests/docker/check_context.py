"""Export only disposable synthetic contexts using the real ignore rules."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[2]
assert "COPY backend/ ./backend/" not in (root / "backend/Dockerfile").read_text(encoding="utf8")
assert "COPY . ." not in (root / "frontend/Dockerfile").read_text(encoding="utf8")
for directory in (root, root / "frontend"):
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "source"
        output = Path(tmp) / "out"
        source.mkdir()
        (source / ".dockerignore").write_bytes((directory / ".dockerignore").read_bytes())
        (source / "Dockerfile").write_text("FROM scratch\nCOPY . /\n")
        for name in (".env", "backend/.env.local", "documents/private.pdf",
                     "backend/chroma_db/chroma.sqlite3", "client.key", "app.py"):
            path = source / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("synthetic")
        subprocess.run(["docker", "build", "--network=none", "--output", f"type=local,dest={output}",
                        str(source)], check=True)
        assert {f.name for f in output.rglob("*") if f.is_file()} <= {"app.py", "Dockerfile", ".dockerignore"}
        assert (output / "app.py").is_file()
        print(directory.name, "context passed")

import json
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas


def corpus():
    path = Path(__file__).resolve().parents[1] / "test_data" / "policies.json"
    return json.loads(path.read_text(encoding="utf-8"))


def generate_documents(directory, pages_by_name=None):
    # The caller supplies a fresh per-test directory. Refuse to overwrite any files.
    directory.mkdir()
    paths = {}
    for name, pages in (pages_by_name or corpus()["documents"]).items():
        path = directory / name
        pdf = Canvas(str(path), invariant=True, pageCompression=0)
        for passage in pages:
            if passage:
                pdf.drawString(50, 750, passage)
            pdf.showPage()
        pdf.save()
        paths[name] = path
    if pages_by_name is not None:
        return paths
    for name, data in {"Empty.pdf": b"", "Broken.pdf": b"%PDF-1.4\ntruncated",
                       "Unsupported.txt": b"Fictional text",
                       "Wrong.txt": paths["Aurora.pdf"].read_bytes()}.items():
        paths[name] = directory / name
        paths[name].write_bytes(data)
    return paths

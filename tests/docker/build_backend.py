"""Build a thin backend derivative from an audited base and two local snapshots."""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

FILES = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
         "special_tokens_map.json", "vocab.txt")
EXTRA = ("modules.json", "sentence_bert_config.json", "1_Pooling/config.json",
         "config_sentence_transformers.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Verified local backend image reference")
    parser.add_argument("embedding", type=Path)
    parser.add_argument("reranker", type=Path)
    parser.add_argument("--tag", default="rag-test-backend:phase3")
    args = parser.parse_args()
    if not args.tag.startswith("rag-test-backend:"):
        parser.error("Choose a test-only output tag starting with rag-test-backend:")
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as scratch:
        context = Path(scratch)
        for name, folder, files in (("embedding", args.embedding, FILES + EXTRA),
                                    ("reranker", args.reranker, FILES)):
            for file in files:
                target = context / "models" / name / file
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(folder / file, target)
        shutil.copyfile(here / "bootstrap.py", context / "bootstrap.py")
        shutil.copyfile(here / "verify_store.py", context / "verify_store.py")
        shutil.copyfile(here / "Dockerfile.backend", context / "Dockerfile")
        subprocess.run(["docker", "build", "--build-arg", "BACKEND_IMAGE=" + args.base,
                        "--tag", args.tag, str(context)], check=True)


if __name__ == "__main__":
    main()

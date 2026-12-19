"""Opt-in Groq replay of five synthetic Phase 6 contexts."""
import argparse
import json
import logging
import os
from pathlib import Path
from time import perf_counter

from tests.evaluation.metrics import fact_score


def main():
    if os.getenv("TEST_LIVE_LLM") != "true":
        raise SystemExit("Pending approval. Set TEST_LIVE_LLM=true only after approval.")
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["before", "after"])
    stage = parser.parse_args().stage
    logging.disable(logging.CRITICAL)
    from groq import Groq
    from backend.app.config import LLM_MODEL, GROQ_API_KEY
    from backend.app.services.llm import get_llm, get_prompt_template
    from backend.app.services.retriever import format_context, resolve_citations

    root = Path(__file__).parents[1]
    data = json.loads((root / "test_data/evaluation_dataset.json").read_text())
    filename = "phase6" if stage == "before" else "phase72-after"
    report = json.loads((root / f"reports/{filename}.json").read_text())
    destination = root / f"reports/phase72-live-{stage}.json"
    if destination.exists():
        raise SystemExit("Existing live results protected")
    selected = {r["id"]: r["selected"] for r in report["questions"]}
    results = []
    model = get_llm()
    model.client = Groq(api_key=GROQ_API_KEY, timeout=30, max_retries=0).chat.completions
    chain = get_prompt_template() | model
    for case in data["cases"]:
        if case["id"] not in ("Q01", "Q10", "Q14", "Q18", "Q22"):
            continue
        chunks = []
        for key in selected[case["id"]]:
            name, page = key.split(":")
            chunks.append(dict(source=name, page_number=page, text=data["documents"][name][int(page)-1]))
        row = {"id": case["id"], "selected": selected[case["id"]]}
        start = perf_counter()
        try:
            message = chain.invoke(dict(context=format_context(chunks), question=case["question"]))
            answer, sources = resolve_citations(message.content, chunks)
            expected = {(r["file"], r["page"]) for r in case["references"]}
            cited = {(s["file"], s["page"]) for s in sources}
            row.update(answer=answer, raw=message.content, usage=message.usage_metadata,
                       citation_match=cited == expected,
                       citations=[(s["file"], s["page"]) for s in sources])
            if case["facts"]:
                row["facts"] = fact_score(message.content, case["facts"])
        except Exception as error:
            row["error"] = type(error).__name__
        row["seconds"] = perf_counter() - start
        results.append(row)
    output = dict(model=LLM_MODEL, temperature=0.2, max_tokens=1024, timeout_seconds=30, retries=0, mode="synthetic replay", review="pending", results=results)
    destination.write_text(json.dumps(output, indent=2))
    if any("error" in r for r in results):
        raise SystemExit("Provider failure. Review live results.")


if __name__ == "__main__":
    main()

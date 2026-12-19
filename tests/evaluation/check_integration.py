"""Validate recorded offline API behavior independently of semantic grading."""
import json
from pathlib import Path

import pytest

root = Path(__file__).parents[1]
cases = json.loads((root / "test_data/evaluation_dataset.json").read_text())["cases"]


@pytest.fixture(scope="module")
def runs():
    reports = []
    for name in ("phase6", "phase72-after"):
        report = json.loads((root / f"reports/{name}.json").read_text())
        assert len(report["questions"]) == len(cases)
        reports.append({q["id"]: q for q in report["questions"]})
    return reports


@pytest.mark.parametrize("case", cases, ids=lambda c: c["id"])
def test_pipeline(case, runs):
    old, row = [run[case["id"]] for run in runs]
    check_pipeline(case, old, row)


def check_pipeline(case, old, row):
    assert row["metadata_ok"] and row["reranked"] and not row["duplicates"]
    assert set(row["selected"]) <= set(row["after_ids"])
    assert row["copied"] and row["citations"] == row["selected"][:1]
    assert len(row["irrelevant"]) <= len(old["irrelevant"])
    if case["answerable"]:
        assert not row["missing"]
        assert row["after"]["recall@5"] >= old["after"]["recall@5"]
        assert all(r["passage"] in row["context"] for r in case["references"])
    if case["category"] in ("direct", "paraphrase"):
        assert row["correct"]

"""Run the existing integration checks against fresh API results."""
import json
from pathlib import Path

import pytest

from tests.evaluation.check_integration import check_pipeline
from tests.evaluation.test_quality import baseline, data, evaluate_case

reference = Path(__file__).parents[1] / "test_data/phase6_reference.json"
original = json.loads(reference.read_text())


@pytest.mark.parametrize("case", data["cases"], ids=lambda c: c["id"])
def test_pipeline(case, baseline, api_client, monkeypatch):
    row = evaluate_case(case, baseline, api_client, monkeypatch)
    check_pipeline(case, original[case["id"]], row)

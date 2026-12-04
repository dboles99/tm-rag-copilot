"""Committed results must agree with the current QA rules (rescore with tm_rag.rescore after a QA change)."""

import json

import pytest

from tm_rag.index import RESULTS_DIR
from tm_rag.rescore import rescore

RESULT_FILES = sorted(RESULTS_DIR.glob("*.json"))


@pytest.mark.parametrize("path", RESULT_FILES, ids=lambda p: p.name)
def test_stored_qa_matches_current_rules(path):
    result = json.loads(path.read_text(encoding="utf-8"))
    updated = rescore(result)
    assert updated["qa_pass_rate"] == result["qa_pass_rate"]
    assert updated["qa_by_check"] == result["qa_by_check"]
    assert [i["qa_passed"] for i in updated["items"]] == [i["qa_passed"] for i in result["items"]]
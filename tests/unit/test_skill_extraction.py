"""Regression set for skill extraction. It was used while writing the rules,
so passing it is not a measure of accuracy on unseen postings."""
import json
from pathlib import Path

import pytest

from jobmarket.normalization.skills import extract_skill_mentions, extract_skills

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "skill_eval.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["text"][:40])
def test_labelled_case(case):
    assert extract_skills(case["text"]) == sorted(case["skills"])


def test_mentions_carry_evidence_and_requirement_level():
    text = "Requirements: Python and SQL. Nice to have: Terraform."
    mentions = {m["skill"]: m for m in extract_skill_mentions(text)}
    assert mentions["Python"]["requirement"] == "required"
    assert mentions["Terraform"]["requirement"] == "preferred"
    assert "Terraform" in mentions["Terraform"]["evidence"]
    assert 0 < mentions["Python"]["confidence"] <= 1

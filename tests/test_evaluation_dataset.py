import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_protocol_has_40_complete_cases_with_required_category_counts():
    cases = [
        json.loads(line)
        for line in (ROOT / "evaluation" / "tests.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert len(cases) == 40
    assert len({case["id"] for case in cases}) == 40
    assert Counter(case["category"] for case in cases) == {
        "in_corpus": 20,
        "absent_from_corpus": 5,
        "multi_step": 10,
        "ambiguous_or_out_of_scope": 5,
    }
    assert all(case.get("query") and case.get("expected_answer") for case in cases)
    assert all(case.get("expected_sources") is not None for case in cases)


def test_multi_step_cases_require_confirmation_before_calendar_action():
    cases = [
        json.loads(line)
        for line in (ROOT / "evaluation" / "tests.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if '"category":"multi_step"' in line
    ]

    assert len(cases) == 10
    assert all(case["expected_final_state"] == "pending_confirmation" for case in cases)
    assert all(
        any(action["tool"] == "create_calendar_ics" for action in case["expected_actions"])
        for case in cases
    )

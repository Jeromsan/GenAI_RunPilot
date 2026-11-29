import json
import sys
from types import SimpleNamespace

import eval as evaluation


def fake_result(level, query):
    base = dict(text="réponse", input_tokens=100, output_tokens=20, latency_ms=1000.0)
    if level == 1:
        return SimpleNamespace(**base, sources=[], hits=[], abstained=False)
    if level in (2, 3):
        tools = [{"name": "calculate_pace", "arguments": {"distance_km": 5, "duration_seconds": 1800},
                  "status": "succeeded", "result": {}},
                 {"name": "create_calendar_ics", "arguments": {}, "status": "pending_confirmation",
                  "result": {}}]
        steps = [{"name": "llm"}, {"name": "llm"}] if level == 2 else [{"name": "planner"}, {"name": "solver"}]
        return SimpleNamespace(**base, state="pending_confirmation", tools=tools, steps=steps,
                               sessions=[{}], ics=None, plan=[])
    return SimpleNamespace(**base)


def test_eval_main_writes_summary_and_table(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "RESULTS", tmp_path)
    monkeypatch.setattr(evaluation, "load_settings",
                        lambda: SimpleNamespace(api_key="k", base_url=None, timeout_seconds=5, model="m"))
    monkeypatch.setattr(evaluation, "OpenAI", lambda **kw: object())
    hit = SimpleNamespace(chunk=SimpleNamespace(document_id="cdc-adult-guidelines", id="c0"), similarity=0.8)
    monkeypatch.setattr(evaluation, "search", lambda q, c, top_k: [hit])
    monkeypatch.setattr(evaluation, "LEVELS", {
        lvl: (lambda q, settings, client, lvl=lvl: fake_result(lvl, q)) for lvl in range(4)})
    monkeypatch.setattr(evaluation, "judge_answer",
                        lambda *a, **k: {"correct": True, "abstained": False, "faithful": None})
    monkeypatch.setattr(sys, "argv", ["eval.py"])
    evaluation.main()

    summary = json.loads(next(tmp_path.glob("*-summary.json")).read_text(encoding="utf-8"))
    assert summary["level_0"]["completed"] == 40
    # the fake tools only match the M01-style cases (5 km in 30 min)
    assert summary["level_2"]["task_success_rate"] == summary["level_3"]["pass3_rate"] == 0.1
    assert summary["level_3"]["mean_llm_calls"] == 2
    assert summary["level_1"]["accuracy_in_corpus"] == 1.0
    table = next(tmp_path.glob("*-table.md")).read_text(encoding="utf-8")
    assert "3 · Plan-and-Execute (ReWOO)" in table and "N2 contre N3" in table

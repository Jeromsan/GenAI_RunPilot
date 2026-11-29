import json
import threading
import time
from types import SimpleNamespace

import pytest

from runpilot.config import Settings
from runpilot.journal import JsonlJournal
from runpilot.planner import (
    PlanError,
    confirm_plan_calendar,
    execute_plan,
    run_planner,
    validate_plan,
)


def completion(content):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                           usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20))


def setup(tmp_path, contents):
    responses = iter(contents)
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return completion(next(responses))

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    settings = Settings("test", "test-model", None, 5, tmp_path / "runs.jsonl")
    return client, settings, JsonlJournal(settings.journal_path), calls


PLAN = {"steps": [
    {"id": "E1", "tool": "calculate_pace",
     "arguments": {"distance_km": 5, "duration_seconds": 1800}, "depends_on": []},
    {"id": "E2", "tool": "get_weather",
     "arguments": {"latitude": 48.8566, "longitude": 2.3522, "date": "2026-12-03"},
     "depends_on": []},
    {"id": "E3", "tool": "create_calendar_ics", "depends_on": ["E1", "E2"], "arguments": {
        "sessions": [{"title": "Footing facile - allure {E1.pace_min_per_km} min/km",
                      "start": "2026-12-03T18:00:00+01:00", "end": "2026-12-03T18:40:00+01:00",
                      "description": "Échauffement, footing, retour au calme."}]}},
]}


def test_validate_plan_accepts_dependencies():
    steps = validate_plan(PLAN)
    assert [s.tool for s in steps] == ["calculate_pace", "get_weather", "create_calendar_ics"]
    assert steps[2].depends_on == ["E1", "E2"]


@pytest.mark.parametrize("bad, message", [
    ({"steps": [{"id": "E1", "tool": "delete_everything", "arguments": {}}]}, "unknown tool"),
    ({"steps": [{"id": "E1", "tool": "calculate_pace", "arguments": {"distance_km": 5}}]}, "arguments"),
    ({"steps": [{"id": "E1", "tool": "calculate_pace", "depends_on": ["E2"],
                 "arguments": {"distance_km": 5, "duration_seconds": 1800}}]}, "dependencies"),
    ({"steps": [{"id": "E1", "tool": "create_calendar_ics", "depends_on": [],
                 "arguments": {"sessions": [{"title": "{E9.pace_min_per_km}"}]}}]}, "placeholder"),
    ({"plan": []}, "steps"),
])
def test_validate_plan_rejects_contract_breaks(bad, message):
    with pytest.raises(PlanError, match=message):
        validate_plan(bad)


def test_independent_steps_run_in_parallel(monkeypatch):
    running, peak, lock = [0], [0], threading.Lock()

    def slow_tool(name, args, client=None):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.05)
        with lock:
            running[0] -= 1
        return {"pace_min_per_km": "6:00"}

    monkeypatch.setattr("runpilot.planner._run_tool", slow_tool)
    steps = validate_plan({"steps": [
        {"id": "E1", "tool": "calculate_pace", "arguments": {"distance_km": 5, "duration_seconds": 1800}},
        {"id": "E2", "tool": "calculate_pace", "arguments": {"distance_km": 10, "duration_seconds": 3600}},
    ]})
    records, _ = execute_plan(steps)
    assert peak[0] == 2
    assert [r["wave"] for r in records] == [1, 1]


def test_planner_executes_plan_and_waits_for_confirmation(tmp_path, monkeypatch):
    monkeypatch.setattr("runpilot.agent.get_weather", lambda latitude, longitude, date: {
        "temperature_min_c": 4, "temperature_max_c": 9, "precipitation_probability_max_pct": 30})
    client, settings, journal, calls = setup(tmp_path, [
        json.dumps(PLAN), "Allure 6:00 min/km, temps frais : séance facile proposée."])
    result = run_planner("Je cours 5 km en 30 min, météo Paris le 2026-12-03, calendrier.",
                         settings=settings, client=client, journal=journal)

    assert len(calls) == 2  # planner + solver
    assert calls[0]["response_format"] == {"type": "json_object"}
    assert result.state == "pending_confirmation"
    assert result.ics is None
    assert [t["wave"] for t in result.tools] == [1, 1, 2]
    assert result.sessions[0]["title"] == "Footing facile - allure 6:00 min/km"
    assert result.input_tokens == 200
    assert "Confirmez explicitement" in result.text

    confirmed = confirm_plan_calendar(result, journal=journal)
    assert confirmed.state == "confirmed"
    assert "BEGIN:VCALENDAR" in confirmed.ics
    events = [json.loads(line)["event"]
              for line in settings.journal_path.read_text(encoding="utf-8").splitlines()]
    assert events == ["plan_execute", "calendar_export"]


def test_invalid_plan_is_repaired_once(tmp_path):
    client, settings, journal, calls = setup(tmp_path, [
        "pas du json", json.dumps({"steps": []}), "Pouvez-vous préciser votre objectif ?"])
    result = run_planner("Fais-moi un plan.", settings=settings, client=client, journal=journal)
    assert len(calls) == 3
    assert [s["status"] for s in result.steps if s["name"] == "plan_validation"] == [
        "failed", "succeeded"]
    assert result.state == "completed"
    assert result.tools == []


def test_failed_tool_skips_dependants(tmp_path, monkeypatch):
    def broken(latitude, longitude, date):
        raise RuntimeError("Open-Meteo is unavailable")

    monkeypatch.setattr("runpilot.agent.get_weather", broken)
    plan = {"steps": [PLAN["steps"][1], {**PLAN["steps"][2], "depends_on": ["E2"],
                                         "arguments": {"sessions": [{
                                             "title": "Footing", "start": "2026-12-03T18:00:00+01:00",
                                             "end": "2026-12-03T18:40:00+01:00"}]}}]}
    client, settings, journal, _ = setup(tmp_path, [json.dumps(plan), "La météo est indisponible."])
    result = run_planner("Météo et calendrier", settings=settings, client=client, journal=journal)
    assert [t["status"] for t in result.tools] == ["failed", "skipped"]
    assert result.state == "completed"


def test_planner_rejects_empty_input():
    with pytest.raises(ValueError, match="must not be empty"):
        run_planner(" ", settings=Settings("t", "m", None, 5, None))


def test_planner_confirmation_requires_preview(tmp_path):
    client, settings, journal, _ = setup(tmp_path, [json.dumps({"steps": []}), "Conseil général."])
    result = run_planner("Explique une progression prudente.", settings=settings,
                         client=client, journal=journal)
    with pytest.raises(PermissionError):
        confirm_plan_calendar(result)


def test_agent_search_corpus_returns_only_relevant_excerpts(monkeypatch):
    from runpilot.agent import _run_tool
    from runpilot.rag.corpus import Chunk

    def chunk(doc):
        return Chunk(f"{doc}-0", doc, "texte", doc, "NHS", "https://x", "cc", "2026", 0)

    hits = [SimpleNamespace(chunk=chunk("nhs-warm-up"), similarity=0.71),
            SimpleNamespace(chunk=chunk("who-physical-activity"), similarity=0.12)]
    monkeypatch.setattr("runpilot.agent.search", lambda query, client, top_k: hits)
    output = _run_tool("search_corpus", {"query": "échauffement"}, client=object())
    assert output["retrieved"] == ["nhs-warm-up", "who-physical-activity"]
    assert [e["document_id"] for e in output["excerpts"]] == ["nhs-warm-up"]
    assert output["found"] is True


def test_plan_without_requested_calendar_is_repaired(tmp_path):
    no_calendar = {"steps": [PLAN["steps"][0]]}
    client, settings, journal, calls = setup(tmp_path, [
        json.dumps(no_calendar), json.dumps({"steps": [PLAN["steps"][0], {
            **PLAN["steps"][2], "depends_on": ["E1"]}]}), "Voici l'aperçu."])
    result = run_planner("Je cours 5 km en 30 min, demande ma confirmation avant le calendrier.",
                         settings=settings, client=client, journal=journal)
    assert len(calls) == 3
    assert "create_calendar_ics" in calls[1]["messages"][-1]["content"]
    assert result.state == "pending_confirmation"

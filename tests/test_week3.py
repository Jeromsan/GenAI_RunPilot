import json
from types import SimpleNamespace

import pytest

from eval import task_success
from runpilot.agent import confirm_calendar, run_agent
from runpilot.config import Settings
from runpilot.journal import JsonlJournal


def call(name, arguments, identifier):
    return SimpleNamespace(id=identifier, function=SimpleNamespace(
        name=name, arguments=json.dumps(arguments)))


def completion(*calls, content=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
        content=content, tool_calls=list(calls)))],
        usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10))


def setup(tmp_path, completions):
    responses = iter(completions)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kwargs: next(responses))))
    settings = Settings("test", "test-model", None, 5, tmp_path / "runs.jsonl")
    return client, settings, JsonlJournal(settings.journal_path)


def test_agent_previews_then_confirms_calendar(tmp_path):
    sessions = [{"title": "Footing facile", "start": "2026-11-26T08:00:00+01:00",
                 "end": "2026-11-26T08:30:00+01:00"}]
    client, settings, journal = setup(tmp_path, [completion(
        call("calculate_pace", {"distance_km": 5, "duration_seconds": 1800}, "pace"),
        call("create_calendar_ics", {"sessions": sessions}, "calendar"))])
    preview = run_agent("Calcule et prépare un calendrier", settings=settings,
                        client=client, journal=journal)
    assert preview.state == "pending_confirmation"
    assert preview.ics is None
    assert preview.input_tokens == 20
    assert preview.tools[0]["result"]["pace_min_per_km"] == "6:00"
    assert preview.tools[1]["status"] == "pending_confirmation"
    assert "BEGIN:VCALENDAR" not in preview.text
    exported = confirm_calendar(preview, journal=journal)
    assert exported.state == "confirmed"
    assert "BEGIN:VEVENT" in exported.ics
    assert [json.loads(line)["event"] for line in settings.journal_path.read_text(encoding="utf-8").splitlines()] == [
        "agent_run", "calendar_export"]


def test_invalid_calendar_is_returned_to_model_for_repair(tmp_path):
    invalid = [{"title": "Course", "start": "2026-11-26T08:00:00",
                "end": "2026-11-26T07:30:00"}]
    client, settings, journal = setup(tmp_path, [
        completion(call("create_calendar_ics", {"sessions": invalid}, "bad")),
        completion(content="Il me faut une date et une heure avec fuseau horaire."),
    ])
    result = run_agent("Prépare une séance", settings=settings, client=client, journal=journal)
    assert result.state == "completed"
    assert result.sessions == []
    assert result.tools[0]["status"] == "failed"
    with pytest.raises(PermissionError):
        confirm_calendar(result, journal=journal)


def test_missing_timezone_is_visible_utc_assumption(tmp_path):
    sessions = [{"title": "Footing", "start": "2026-11-27T08:00:00",
                 "end": "2026-11-27T08:30:00"}]
    client, settings, journal = setup(tmp_path, [completion(
        call("create_calendar_ics", {"sessions": sessions}, "calendar"))])
    result = run_agent("Prépare une séance au calendrier", settings=settings,
                       client=client, journal=journal)
    assert result.state == "pending_confirmation"
    assert result.sessions[0]["start"].endswith("+00:00")
    assert "UTC supposé" in result.sessions[0]["description"]


def test_agent_reminds_model_of_requested_calendar(tmp_path):
    sessions = [{"title": "Footing", "start": "2026-11-27T08:00:00+01:00",
                 "end": "2026-11-27T08:30:00+01:00"}]
    client, settings, journal = setup(tmp_path, [
        completion(content="Voici une idée de séance."),
        completion(call("create_calendar_ics", {"sessions": sessions}, "calendar")),
    ])
    result = run_agent("Prépare une séance au calendrier", settings=settings,
                       client=client, journal=journal)
    assert result.state == "pending_confirmation"
    assert [step["name"] for step in result.steps].count("calendar_reminder") == 1


def test_task_success_checks_actions_and_pending_state():
    case = {"expected_final_state": "pending_confirmation", "expected_actions": [
        {"tool": "calculate_pace", "args": {"distance_km": 5, "duration_seconds": 1800}},
        {"tool": "create_calendar_ics", "state": "pending_confirmation"}]}
    result = {"state": "pending_confirmation", "tools": [
        {"name": "calculate_pace", "status": "succeeded",
         "arguments": {"distance_km": 5, "duration_seconds": 1800}},
        {"name": "create_calendar_ics", "status": "pending_confirmation", "arguments": {}}]}
    assert task_success(case, result)
    assert not task_success(case, {**result, "state": "confirmed"})
    assert not task_success(case, {**result, "tools": result["tools"][1:]})

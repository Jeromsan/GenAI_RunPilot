import json
from pathlib import Path

import pytest

from runpilot.config import Settings
from runpilot.journal import JsonlJournal
from runpilot.planner import (
    build_plan,
    confirm_plan_calendar,
    run_planner,
)


def test_build_plan_has_dependencies_and_three_tools():
    plan = build_plan(
        "Je cours 5 km en 30 minutes à (48.8566, 2.3522) "
        "le 2026-11-25. Prépare le calendrier."
    )

    assert [step.tool for step in plan] == [
        "calculate_pace",
        "get_weather",
        "create_calendar_ics",
    ]
    assert plan[2].depends_on == ["calculer_allure", "consulter_meteo"]


def test_planner_executes_tools_and_waits_for_confirmation(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "runpilot.planner.calculate_pace",
        lambda distance_km, duration_seconds: {
            "pace_min_per_km": "6:00"
        },
    )
    monkeypatch.setattr(
        "runpilot.planner.get_weather",
        lambda latitude, longitude, date: {
            "temperature_min_c": 4,
            "temperature_max_c": 12,
            "precipitation_probability_max_percent": 30,
        },
    )

    settings = Settings("test", "test-model", None, 5,
                        tmp_path / "runs.jsonl")
    result = run_planner(
        "Je cours 5 km en 30 minutes à (48.8566, 2.3522) "
        "le 2026-11-25. Prépare le calendrier.",
        settings=settings,
        journal=JsonlJournal(settings.journal_path),
    )

    assert result.state == "pending_confirmation"
    assert [step["tool"] for step in result.plan] == [
        "calculate_pace",
        "get_weather",
        "create_calendar_ics",
    ]
    assert result.sessions
    assert result.ics is None
    assert "Allure moyenne : 6:00 min/km." in result.text

    confirmed = confirm_plan_calendar(
        result,
        settings=settings,
        journal=JsonlJournal(settings.journal_path),
    )
    assert confirmed.state == "confirmed"
    assert "BEGIN:VCALENDAR" in confirmed.ics
    events = [
        json.loads(line)["event"]
        for line in settings.journal_path.read_text(encoding="utf-8").splitlines()
    ]
    assert events == ["plan_execute", "calendar_export"]


def test_planner_rejects_empty_input():
    with pytest.raises(ValueError, match="must not be empty"):
        build_plan(" ")


def test_planner_confirmation_requires_preview(tmp_path):
    result = run_planner(
        "Explique une progression prudente.",
        settings=Settings("test", "test-model", None, 5,
                          tmp_path / "runs.jsonl"),
        journal=JsonlJournal(tmp_path / "runs.jsonl"),
    )
    with pytest.raises(PermissionError):
        confirm_plan_calendar(result)

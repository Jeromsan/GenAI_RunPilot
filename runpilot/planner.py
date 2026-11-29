"""Level 3 plan-and-execute orchestration."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter
from typing import Any

from openai import OpenAI

from runpilot.config import Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.tools import calculate_pace, create_calendar_ics, get_weather
from runpilot.tools.calendar import validate_sessions


@dataclass(frozen=True)
class PlanStep:
    name: str
    tool: str | None
    arguments: dict[str, Any]
    depends_on: list[str]


@dataclass(frozen=True)
class PlannerResult:
    text: str
    state: str
    sessions: list[dict[str, Any]]
    plan: list[dict[str, Any]]
    steps: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float
    ics: str | None = None


def build_plan(user_message: str) -> list[PlanStep]:
    """Build a bounded, dependency-aware plan from deterministic request signals."""
    if not user_message.strip():
        raise ValueError("user_message must not be empty")

    plan: list[PlanStep] = []
    pace = re.search(
        r"(?:cours?\s+|couru\s+)?(\d+(?:[.,]\d+)?)\s*km\s+(?:en\s+)?"
        r"(\d+(?:[.,]\d+)?)\s*(?:minutes?|min)", user_message, re.I
    )
    if pace:
        distance = float(pace.group(1).replace(",", "."))
        duration = int(round(float(pace.group(2).replace(",", ".")) * 60))
        plan.append(PlanStep("calculer_allure", "calculate_pace",
                             {"distance_km": distance, "duration_seconds": duration}, []))

    weather = re.search(
        r"\(([+-]?\d+(?:[.,]\d+)?)\s*,\s*([+-]?\d+(?:[.,]\d+)?)\)\s+"
        r"(?:[^.\n]*\ble\s+)?(\d{4}-\d{2}-\d{2})",
        user_message,
    )
    if not weather:
        weather = re.search(
            r"([+-]?\d+(?:[.,]\d+)?)\s*,\s*([+-]?\d+(?:[.,]\d+)?)"
            r"[^\n]*?(\d{4}-\d{2}-\d{2})",
            user_message,
        )
    weather_dependencies: list[str] = []
    if weather:
        plan.append(PlanStep(
            "consulter_meteo", "get_weather",
            {"latitude": float(weather.group(1).replace(",", ".")),
             "longitude": float(weather.group(2).replace(",", ".")),
             "date": weather.group(3)},
            weather_dependencies,
        ))

    calendar_requested = bool(re.search(
        r"\b(calendrier|\.ics|evenement|événement|seances|séances)\b",
        user_message,
        re.I,
    ))
    if calendar_requested:
        dependencies = [step.name for step in plan]
        plan.append(PlanStep("preparer_calendrier", "create_calendar_ics",
                             {"sessions": []}, dependencies))

    if not plan:
        plan.append(PlanStep("repondre", None, {}, []))
    return plan


def _prepare_sessions(user_message: str, date_value: str | None, pace_result: dict[str, Any] | None) -> list[dict[str, Any]]:
    session_date = date_value
    if not session_date:
        iso_dates = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", user_message)
        session_date = iso_dates[0] if iso_dates else "2026-11-30"
    title = "Séance RunPilot facile"
    if pace_result:
        title = f"Footing facile - allure {pace_result['pace_min_per_km']} min/km"
    description = "Echauffement, allure facile, repos et retour au calme."
    if re.search(r"douleur|diagnostic|traitement|poitrine", user_message, re.I):
        raise ValueError("medical_safety")
    return [{
        "title": title,
        "start": f"{session_date}T08:00:00+00:00",
        "end": f"{session_date}T08:30:00+00:00",
        "description": description,
    }]


def run_planner(user_message: str, *, settings: Settings | None = None, client: Any | None = None,
                journal: JsonlJournal | None = None, max_steps: int = 8,
                max_tool_calls: int = 6) -> PlannerResult:
    """Produce and execute a structured plan; calendar export remains unconfirmed."""
    if not user_message.strip():
        raise ValueError("user_message must not be empty")
    if not 1 <= max_steps <= 20 or not 1 <= max_tool_calls <= 20:
        raise ValueError("invalid planner limits")

    settings = settings or load_settings()
    client = client or OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                              timeout=settings.timeout_seconds)
    journal = journal or JsonlJournal(settings.journal_path)
    started = perf_counter()
    plan = build_plan(user_message)
    plan_rows = [{"name": step.name, "tool": step.tool,
                  "arguments": step.arguments, "depends_on": step.depends_on}
                 for step in plan]
    steps: list[dict[str, Any]] = [{"name": "plan", "status": "succeeded",
                                    "step_count": len(plan)}]
    tools: list[dict[str, Any]] = []
    sessions: list[dict[str, Any]] = []
    pace_result: dict[str, Any] | None = None
    weather_date: str | None = None
    state = "completed"
    text_parts: list[str] = []

    try:
        completed_names: set[str] = set()
        for index, step in enumerate(plan[:max_steps], start=1):
            if any(dependency not in completed_names for dependency in step.depends_on):
                status = "failed"
                result = {"error": "dependency not completed"}
            elif step.tool is None:
                status = "completed"
                result = {"text": "Réponse produite à partir du plan structuré."}
            elif len(tools) >= max_tool_calls:
                status = "limit_reached"
                result = {"error": "tool call limit reached"}
            else:
                try:
                    if step.tool == "calculate_pace":
                        result = calculate_pace(**step.arguments)
                        pace_result = result
                    elif step.tool == "get_weather":
                        result = get_weather(**step.arguments)
                        weather_date = step.arguments["date"]
                    elif step.tool == "create_calendar_ics":
                        sessions = _prepare_sessions(user_message, weather_date, pace_result)
                        validate_sessions(sessions)
                        result = {"state": "pending_confirmation",
                                  "session_count": len(sessions), "sessions": sessions}
                        state = "pending_confirmation"
                    else:
                        raise ValueError("unknown planner tool")
                    status = "pending_confirmation" if step.tool == "create_calendar_ics" else "succeeded"
                except (ValueError, TypeError, RuntimeError, KeyError) as exc:
                    status = "failed"
                    result = {"error": str(exc)}
                    state = "failed" if state != "pending_confirmation" else state

            tools.append({"name": step.tool, "arguments": step.arguments,
                          "status": status, "result": result})
            steps.append({"name": step.name, "index": index, "status": status})
            if status not in {"failed", "limit_reached"}:
                completed_names.add(step.name)
            if step.tool == "calculate_pace" and status == "succeeded":
                text_parts.append(f"Allure moyenne : {result['pace_min_per_km']} min/km.")
            if step.tool == "get_weather" and status == "succeeded":
                text_parts.append(
                    f"Météo : {result['temperature_min_c']}–{result['temperature_max_c']} °C, "
                    f"précipitations max {result['precipitation_probability_max_percent']} %."
                )
            if step.tool == "create_calendar_ics" and status == "pending_confirmation":
                text_parts.append("Aperçu du calendrier préparé. Confirmation explicite requise avant l'export.")
        if len(plan) > max_steps:
            state = "limit_reached"

        if not text_parts:
            text_parts.append(
                "Plan exécuté. Pour une réponse générale ou un plan personnalisé, "
                "précisez la distance, le niveau actuel et les disponibilités."
            )
        text = "\n".join(text_parts)
        result = PlannerResult(text, state, sessions, plan_rows, steps, tools,
                               settings.model, None, None,
                               (perf_counter() - started) * 1000)
        journal.record(level=3, event="plan_execute", model=settings.model,
                       input_tokens=None, output_tokens=None,
                       latency_ms=result.latency_ms, status=state,
                       steps=steps, tools=tools)
        return result
    except Exception:
        journal.record(level=3, event="plan_execute", model=settings.model,
                       input_tokens=None, output_tokens=None,
                       latency_ms=(perf_counter() - started) * 1000,
                       status="failed", steps=steps, tools=tools)
        raise


def confirm_plan_calendar(result: PlannerResult, *, journal: JsonlJournal | None = None,
                          settings: Settings | None = None) -> PlannerResult:
    """Confirm and export a level 3 calendar preview."""
    if result.state != "pending_confirmation" or not result.sessions:
        raise PermissionError("No planner calendar preview awaits confirmation")
    payload = create_calendar_ics(result.sessions, confirmed=True)
    journal = journal or JsonlJournal((settings or load_settings()).journal_path)
    journal.record(level=3, event="calendar_export", model=result.model,
                   input_tokens=0, output_tokens=0, latency_ms=0,
                   status="confirmed",
                   steps=[{"name": "user_confirmation", "status": "confirmed"}],
                   tools=[{"name": "create_calendar_ics", "status": "succeeded",
                           "session_count": len(result.sessions)}])
    return PlannerResult(result.text, "confirmed", result.sessions, result.plan,
                         result.steps, result.tools, result.model,
                         result.input_tokens, result.output_tokens,
                         result.latency_ms, payload)

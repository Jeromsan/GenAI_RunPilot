"""Bounded N2 tool-calling agent with a separate calendar confirmation step."""

import json
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from time import perf_counter
from typing import Any

from openai import OpenAI

from runpilot.config import Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.rag.index import search
from runpilot.tools import calculate_pace, create_calendar_ics, get_weather
from runpilot.tools.calendar import validate_sessions


TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "search_corpus",
     "description": "Cherche dans les guides sourcés (CDC, NHS, OMS, MedlinePlus) les extraits utiles à la question.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                    "required": ["query"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "calculate_pace", "description": "Calcule l'allure moyenne d'une course.",
     "parameters": {"type": "object", "properties": {"distance_km": {"type": "number"},
                                               "duration_seconds": {"type": "number"}},
                    "required": ["distance_km", "duration_seconds"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "get_weather", "description": "Prévisions Open-Meteo sur une date dans les 16 prochains jours. Coordonnées requises.",
     "parameters": {"type": "object", "properties": {"latitude": {"type": "number"},
                                               "longitude": {"type": "number"}, "date": {"type": "string"}},
                    "required": ["latitude", "longitude", "date"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "create_calendar_ics",
     "description": "Prépare un aperçu de calendrier. L'export ICS attend une confirmation explicite de l'utilisateur.",
     "parameters": {"type": "object", "properties": {"sessions": {"type": "array", "items": {
         "type": "object", "properties": {"title": {"type": "string"}, "start": {"type": "string"},
                                        "end": {"type": "string"}, "description": {"type": "string"}},
         "required": ["title", "start", "end"], "additionalProperties": False}}},
                    "required": ["sessions"], "additionalProperties": False}}},
]

SYSTEM_PROMPT = """Tu es RunPilot, coach de course prudent. Réponds en français.
Utilise les outils pour tout calcul d'allure, toute météo et toute préparation de calendrier demandés.
Pour un conseil d'entraînement ou une question factuelle, appelle d'abord search_corpus et cite
les sources utilisées sous la forme [document_id]. Si les extraits ne répondent pas, dis-le
au lieu d'inventer.
N'appelle calculate_pace que si une distance et une durée de course sont fournies.
N'appelle get_weather que si les coordonnées et une date sont fournies.
N'appelle create_calendar_ics que si un calendrier ou un événement est demandé explicitement.
Ne prétends jamais avoir utilisé un outil s'il a échoué. N'invente ni météo ni résultats.
Pour un calendrier, propose des séances prudentes et datées avec heures, fuseau UTC explicite.
Si la date ou l'horaire manque, propose un créneau raisonnable et indique que c'est une hypothèse.
L'outil calendrier prépare seulement un aperçu : l'utilisateur devra confirmer avant l'export ICS.
Respecte les jours de repos, l'échauffement et le retour au calme. Demande des précisions si
les informations sont trop ambiguës. Ne donne ni diagnostic ni traitement médical.
La date du jour est {today}."""


@dataclass(frozen=True)
class AgentResult:
    text: str
    state: str
    sessions: list[dict[str, Any]]
    steps: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float
    ics: str | None = None


def calendar_is_requested(user_message: str) -> bool:
    """Business rule shared by N2 and N3: an explicit calendar request needs a preview."""
    return bool(re.search(r"calendrier|\.ics\b|événement calendrier|evenement calendrier",
                          user_message, re.I))


def _arguments(call: Any) -> dict[str, Any]:
    value = json.loads(call.function.arguments)
    if not isinstance(value, dict):
        raise ValueError("tool arguments must be an object")
    return value


def search_corpus(query: str, client: Any, *, top_k: int = 5) -> dict[str, Any]:
    """Return the corpus excerpts above the N1 abstention threshold."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a nonempty string")
    if client is None:
        raise RuntimeError("search_corpus needs an embeddings client")
    threshold = float(os.getenv("RUNPILOT_RAG_MIN_SIMILARITY", "0.40"))
    hits = search(query, client, top_k=top_k)
    relevant = [hit for hit in hits if hit.similarity >= threshold]
    return {"retrieved": [hit.chunk.document_id for hit in hits],
            "excerpts": [{"document_id": hit.chunk.document_id, "title": hit.chunk.title,
                          "url": hit.chunk.url, "similarity": round(hit.similarity, 3),
                          "text": hit.chunk.text} for hit in relevant],
            "found": bool(relevant)}


def _run_tool(name: str, args: dict[str, Any], client: Any | None = None) -> Any:
    expected = {"search_corpus": {"query"},
                "calculate_pace": {"distance_km", "duration_seconds"},
                "get_weather": {"latitude", "longitude", "date"},
                "create_calendar_ics": {"sessions"}}
    if name not in expected or set(args) != expected[name]:
        raise ValueError("unknown tool or invalid arguments")
    if name == "search_corpus":
        return search_corpus(args["query"], client)
    if name == "calculate_pace":
        return calculate_pace(**args)
    if name == "get_weather":
        return get_weather(**args)
    if not isinstance(args["sessions"], list):
        raise ValueError("sessions must be a list")
    sessions = []
    for session in args["sessions"]:
        if not isinstance(session, dict):
            raise ValueError("each session must be an object")
        prepared = dict(session)
        assumed_utc = False
        for field in ("start", "end"):
            try:
                moment = datetime.fromisoformat(prepared[field])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("sessions need ISO start and end datetimes") from exc
            if moment.tzinfo is None:
                prepared[field] = moment.replace(tzinfo=timezone.utc).isoformat()
                assumed_utc = True
        if assumed_utc:
            prepared["description"] = (str(prepared.get("description", "")) +
                                       " Fuseau non précisé : UTC supposé.").strip()
        sessions.append(prepared)
    validate_sessions(sessions)
    return {"state": "pending_confirmation", "session_count": len(sessions), "sessions": sessions}


def run_agent(user_message: str, *, settings: Settings | None = None, client: Any | None = None,
              journal: JsonlJournal | None = None, max_turns: int = 6, max_tool_calls: int = 8) -> AgentResult:
    if not user_message.strip():
        raise ValueError("user_message must not be empty")
    if not 1 <= max_turns <= 12 or not 1 <= max_tool_calls <= 20:
        raise ValueError("invalid agent limits")
    settings = settings or load_settings()
    client = client or OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                              timeout=settings.timeout_seconds)
    journal = journal or JsonlJournal(settings.journal_path)
    started = perf_counter()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT.format(today=date.today().isoformat())},
        {"role": "user", "content": user_message},
    ]
    steps: list[dict[str, Any]] = []
    tools: list[dict[str, Any]] = []
    input_tokens = output_tokens = 0
    usage_available = True
    sessions: list[dict[str, Any]] = []
    state = "completed"
    text = ""
    calendar_requested = calendar_is_requested(user_message)
    calendar_reminded = False
    try:
        for turn in range(max_turns):
            completion = client.chat.completions.create(model=settings.model, messages=messages,
                                                        tools=TOOL_SCHEMAS, tool_choice="auto",
                                                        reasoning_effort="none")
            if not completion.choices:
                raise RuntimeError("The model returned no choices")
            usage = completion.usage
            if usage is None:
                usage_available = False
            else:
                input_tokens += usage.prompt_tokens
                output_tokens += usage.completion_tokens
            message = completion.choices[0].message
            calls = list(message.tool_calls or [])
            steps.append({"name": "llm", "turn": turn + 1, "status": "succeeded", "tool_calls": len(calls)})
            if not calls:
                text = (message.content or "").strip()
                if not text:
                    raise RuntimeError("The model returned an empty response")
                if calendar_requested and not sessions and not calendar_reminded and turn + 1 < max_turns:
                    calendar_reminded = True
                    messages.append({"role": "assistant", "content": text})
                    messages.append({"role": "user", "content":
                                     "Tu as omis l'aperçu du calendrier demandé. Appelle create_calendar_ics "
                                     "avec des séances datées et une heure hypothétique si nécessaire. "
                                     "Ne produis pas de fichier avant ma confirmation."})
                    steps.append({"name": "calendar_reminder", "status": "succeeded"})
                    continue
                break
            if len(tools) + len(calls) > max_tool_calls:
                state = "limit_reached"
                text = "La limite d'appels aux outils a été atteinte. Reformulez la demande."
                break
            messages.append({"role": "assistant", "content": message.content,
                             "tool_calls": [call.model_dump(exclude_none=True) if hasattr(call, "model_dump")
                                            else {"id": call.id, "type": "function", "function": {
                                                "name": call.function.name, "arguments": call.function.arguments}}
                                            for call in calls]})
            pending = False
            for call in calls:
                name = call.function.name
                args = {}
                try:
                    args = _arguments(call)
                    output = _run_tool(name, args, client)
                    status = "pending_confirmation" if name == "create_calendar_ics" else "succeeded"
                    if status == "pending_confirmation":
                        sessions = output["sessions"]
                        pending = True
                except (ValueError, TypeError, RuntimeError, KeyError, FileNotFoundError) as exc:
                    output = {"error": str(exc)}
                    status = "failed"
                tools.append({"name": name, "arguments": args, "status": status, "result": output})
                steps.append({"name": name, "status": status})
                messages.append({"role": "tool", "tool_call_id": call.id,
                                 "content": json.dumps(output, ensure_ascii=False)})
            if pending:
                state = "pending_confirmation"
                details = [f"{s['title']} : {s['start']} → {s['end']}" for s in sessions]
                results = [f"{t['name']} : {json.dumps(t['result'], ensure_ascii=False)}"
                           for t in tools if t["status"] == "succeeded" and t["name"] != "search_corpus"]
                text = "Aperçu du calendrier :\n" + "\n".join(details)
                if results:
                    text = "Résultats des outils :\n" + "\n".join(results) + "\n\n" + text
                text += "\nConfirmez explicitement pour exporter le fichier .ics."
                break
        else:
            state = "limit_reached"
            text = "La limite d'étapes a été atteinte. Reformulez la demande."
        result = AgentResult(text, state, sessions, steps, tools, settings.model,
                             input_tokens if usage_available else None,
                             output_tokens if usage_available else None,
                             (perf_counter() - started) * 1000)
        journal.record(level=2, event="agent_run", model=settings.model,
                       input_tokens=result.input_tokens, output_tokens=result.output_tokens,
                       latency_ms=result.latency_ms, status=state, steps=steps, tools=tools)
        return result
    except Exception:
        journal.record(level=2, event="agent_run", model=settings.model,
                       input_tokens=input_tokens if usage_available else None,
                       output_tokens=output_tokens if usage_available else None,
                       latency_ms=(perf_counter() - started) * 1000,
                       status="failed", steps=steps, tools=tools)
        raise


def confirm_calendar(result: AgentResult, *, journal: JsonlJournal | None = None,
                     settings: Settings | None = None) -> AgentResult:
    """Export only the sessions from a prior pending result after UI confirmation."""
    if result.state != "pending_confirmation" or not result.sessions:
        raise PermissionError("No calendar preview awaits confirmation")
    payload = create_calendar_ics(result.sessions, confirmed=True)
    journal = journal or JsonlJournal((settings or load_settings()).journal_path)
    journal.record(level=2, event="calendar_export", model=result.model,
                   input_tokens=0, output_tokens=0, latency_ms=0, status="confirmed",
                   steps=[{"name": "user_confirmation", "status": "confirmed"}],
                   tools=[{"name": "create_calendar_ics", "status": "succeeded",
                           "session_count": len(result.sessions)}])
    return AgentResult(result.text, "confirmed", result.sessions, result.steps, result.tools,
                       result.model, result.input_tokens, result.output_tokens,
                       result.latency_ms, payload)

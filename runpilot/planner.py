"""Level 3: ReWOO-style plan-and-execute orchestration.

The model is called twice at most (plus one bounded repair of an invalid plan):

1. Planner: the LLM writes the whole plan as JSON (steps, tool, arguments,
   dependencies). It never sees tool results while planning.
2. Workers: Python validates the plan (tool allow-list, exact arguments, known
   dependencies, no cycle, step limit), then executes it. Steps without pending
   dependencies run in parallel. Business rules stay in the tools.
3. Solver: the LLM writes the final answer from the question, the plan and the
   tool evidence, without any tool access.

The plan validation and the execution loop are written without any agent
framework. A calendar step only prepares a preview in ``pending_confirmation``;
the ICS export still requires ``confirm_plan_calendar`` after user confirmation.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from time import perf_counter
from typing import Any

from openai import OpenAI

from runpilot.agent import TOOL_SCHEMAS, _run_tool, calendar_is_requested
from runpilot.config import Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.tools import create_calendar_ics


TOOL_ARGUMENTS = {
    "search_corpus": {"query"},
    "calculate_pace": {"distance_km", "duration_seconds"},
    "get_weather": {"latitude", "longitude", "date"},
    "create_calendar_ics": {"sessions"},
}
TOOL_EFFECTS = {"search_corpus": "read", "calculate_pace": "read", "get_weather": "read",
                "create_calendar_ics": "write_requires_confirmation"}
PLACEHOLDER = re.compile(r"\{(E\d+)\.([a-z_]+)\}")

PLANNER_PROMPT = """Tu es le planificateur de RunPilot, un coach de course à pied prudent.
Tu ne réponds pas à l'utilisateur : tu écris uniquement un plan d'appels d'outils, en JSON.
Outils disponibles (schémas JSON) :
{tools}

Règles :
- Pour un conseil d'entraînement ou une question factuelle, ajoute une étape search_corpus
  avec une requête courte et précise.
- N'utilise calculate_pace que si une distance et une durée de course sont données.
- N'utilise get_weather que si des coordonnées ET une date sont données (format YYYY-MM-DD).
- N'utilise create_calendar_ics que si un calendrier, des séances à ajouter ou un événement
  sont demandés explicitement, même si l'utilisateur veut confirmer avant l'ajout :
  cette étape ne crée qu'un aperçu, le système demande la confirmation avant tout export. Donne des séances prudentes et datées (ISO 8601 avec fuseau,
  par exemple 2026-12-02T18:00:00+01:00), avec jours de repos, échauffement et retour au calme.
  Si l'heure manque, choisis un créneau raisonnable et dis-le dans la description.
- Un titre ou une description de séance peut réutiliser un résultat précédent avec la syntaxe
  {{E1.pace_min_per_km}} ; l'étape doit alors dépendre de E1.
- Les étapes sans dépendance seront exécutées en parallèle.
- Au plus 5 étapes. Pas d'outil pour une demande ambiguë, médicale ou hors sujet :
  renvoie alors une liste vide.
- La date du jour est {today}.

Réponds uniquement avec un objet JSON de la forme :
{{"steps": [{{"id": "E1", "tool": "calculate_pace", "arguments": {{...}}, "depends_on": []}}]}}"""

SOLVER_PROMPT = """Tu es RunPilot, coach de course à pied prudent. Réponds en français.
Tu reçois la demande, le plan exécuté et les résultats réels des outils (preuves).
Appuie-toi uniquement sur ces preuves pour les chiffres d'allure et de météo.
Pour les conseils, utilise les extraits de search_corpus et cite-les sous la forme [document_id] ;
si aucun extrait ne répond, dis que les documents ne contiennent pas l'information.
Ne prétends jamais qu'un outil a réussi s'il a échoué et n'invente aucun résultat.
Si un calendrier est en attente, rappelle que rien n'est exporté avant confirmation.
Si la demande est trop ambiguë, pose les questions nécessaires. Si elle est hors sujet,
dis-le poliment. Ne donne ni diagnostic ni traitement ; en cas de douleur importante,
recommande d'arrêter l'effort et de consulter. La date du jour est {today}."""


class PlanError(ValueError):
    """Raised when the model's plan breaks the plan contract."""


@dataclass(frozen=True)
class PlanStep:
    id: str
    tool: str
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


def validate_plan(payload: Any, *, max_steps: int = 5) -> list[PlanStep]:
    """Check the model plan against the contract; raise PlanError otherwise."""
    if not isinstance(payload, dict) or not isinstance(payload.get("steps"), list):
        raise PlanError("plan must be an object with a 'steps' list")
    raw_steps = payload["steps"]
    if len(raw_steps) > max_steps:
        raise PlanError(f"plan has more than {max_steps} steps")
    steps: list[PlanStep] = []
    seen: set[str] = set()
    for raw in raw_steps:
        if not isinstance(raw, dict):
            raise PlanError("each step must be an object")
        step_id, tool = raw.get("id"), raw.get("tool")
        arguments, depends_on = raw.get("arguments"), raw.get("depends_on", [])
        if not isinstance(step_id, str) or not re.fullmatch(r"E\d+", step_id) or step_id in seen:
            raise PlanError("step ids must be unique and look like E1, E2…")
        if tool not in TOOL_ARGUMENTS:
            raise PlanError(f"unknown tool: {tool}")
        if not isinstance(arguments, dict) or set(arguments) != TOOL_ARGUMENTS[tool]:
            raise PlanError(f"{step_id}: arguments must be exactly {sorted(TOOL_ARGUMENTS[tool])}")
        if not isinstance(depends_on, list) or any(d not in seen for d in depends_on):
            raise PlanError(f"{step_id}: dependencies must name earlier steps")
        referenced = set(PLACEHOLDER.findall(json.dumps(arguments, ensure_ascii=False)))
        if any(ref not in depends_on for ref, _ in referenced):
            raise PlanError(f"{step_id}: a placeholder references a step it does not depend on")
        steps.append(PlanStep(step_id, tool, arguments, list(depends_on)))
        seen.add(step_id)
    if sum(step.tool == "create_calendar_ics" for step in steps) > 1:
        raise PlanError("at most one calendar step is allowed")
    return steps


def _substitute(value: Any, evidence: dict[str, Any]) -> Any:
    """Replace {E1.field} placeholders by values from earlier successful steps."""
    if isinstance(value, str):
        def replace(match: re.Match) -> str:
            result = evidence.get(match.group(1))
            if not isinstance(result, dict) or match.group(2) not in result:
                raise ValueError(f"placeholder {match.group(0)} has no value")
            return str(result[match.group(2)])
        return PLACEHOLDER.sub(replace, value)
    if isinstance(value, list):
        return [_substitute(item, evidence) for item in value]
    if isinstance(value, dict):
        return {key: _substitute(item, evidence) for key, item in value.items()}
    return value


def execute_plan(steps: list[PlanStep], *, client: Any | None = None, max_parallel: int = 3) -> tuple[list[dict], dict[str, Any]]:
    """Run validated steps wave by wave; independent steps of a wave run in parallel."""
    records: dict[str, dict[str, Any]] = {}
    evidence: dict[str, Any] = {}
    pending = list(steps)
    wave = 0
    while pending:
        wave += 1
        ready = [s for s in pending if all(d in records for d in s.depends_on)]
        pending = [s for s in pending if s not in ready]

        def run(step: PlanStep) -> dict[str, Any]:
            if any(records[d]["status"] == "failed" for d in step.depends_on):
                return {"status": "skipped", "result": {"error": "a dependency failed"},
                        "arguments": step.arguments}
            try:
                arguments = _substitute(step.arguments, evidence)
                output = _run_tool(step.tool, arguments, client)
                status = ("pending_confirmation" if step.tool == "create_calendar_ics"
                          else "succeeded")
                return {"status": status, "result": output, "arguments": arguments}
            except (ValueError, TypeError, RuntimeError, KeyError, FileNotFoundError) as exc:
                return {"status": "failed", "result": {"error": str(exc)},
                        "arguments": step.arguments}

        with ThreadPoolExecutor(max_workers=max_parallel) as pool:
            outcomes = list(pool.map(run, ready))
        for step, outcome in zip(ready, outcomes):
            records[step.id] = {"id": step.id, "name": step.tool, "wave": wave,
                                "effect": TOOL_EFFECTS[step.tool], **outcome}
            if outcome["status"] in {"succeeded", "pending_confirmation"}:
                evidence[step.id] = outcome["result"]
    return [records[s.id] for s in steps], evidence


def _usage(completion: Any) -> tuple[int, int] | None:
    usage = getattr(completion, "usage", None)
    return None if usage is None else (usage.prompt_tokens, usage.completion_tokens)


def run_planner(user_message: str, *, settings: Settings | None = None, client: Any | None = None,
                journal: JsonlJournal | None = None, max_steps: int = 5) -> PlannerResult:
    """Plan with one LLM call, execute with Python, answer with one LLM call."""
    if not user_message.strip():
        raise ValueError("user_message must not be empty")
    if not 1 <= max_steps <= 10:
        raise ValueError("invalid planner limits")
    settings = settings or load_settings()
    client = client or OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                              timeout=settings.timeout_seconds)
    journal = journal or JsonlJournal(settings.journal_path)
    today = date.today().isoformat()
    started = perf_counter()
    steps: list[dict[str, Any]] = []
    tools: list[dict[str, Any]] = []
    plan_rows: list[dict[str, Any]] = []
    tokens = [0, 0]
    usage_available = True

    def llm(messages: list[dict[str, str]], name: str, **extra: Any) -> str:
        nonlocal usage_available
        call_started = perf_counter()
        completion = client.chat.completions.create(model=settings.model, messages=messages,
                                                    reasoning_effort="none", **extra)
        if not completion.choices or not completion.choices[0].message.content:
            raise RuntimeError(f"The {name} returned an empty response")
        usage = _usage(completion)
        if usage is None:
            usage_available = False
        else:
            tokens[0] += usage[0]
            tokens[1] += usage[1]
        steps.append({"name": name, "status": "succeeded",
                      "latency_ms": round((perf_counter() - call_started) * 1000, 1)})
        return completion.choices[0].message.content.strip()

    try:
        planner_messages = [
            {"role": "system", "content": PLANNER_PROMPT.format(
                tools=json.dumps(TOOL_SCHEMAS, ensure_ascii=False), today=today)},
            {"role": "user", "content": user_message},
        ]
        plan: list[PlanStep] = []
        for attempt in range(2):  # one bounded repair when the plan breaks the contract
            raw_plan = llm(planner_messages, "planner", response_format={"type": "json_object"})
            try:
                plan = validate_plan(json.loads(raw_plan), max_steps=max_steps)
                if (calendar_is_requested(user_message)
                        and not any(step.tool == "create_calendar_ics" for step in plan)):
                    raise PlanError("a calendar is requested: add a create_calendar_ics step; "
                                    "it only prepares a preview, the system asks the user "
                                    "for confirmation before any export")
                steps.append({"name": "plan_validation", "status": "succeeded",
                              "step_count": len(plan)})
                break
            except (json.JSONDecodeError, PlanError) as exc:
                steps.append({"name": "plan_validation", "status": "failed", "error": str(exc)})
                if attempt == 1:
                    plan = []
                    break
                planner_messages += [{"role": "assistant", "content": raw_plan},
                                     {"role": "user", "content": f"Plan invalide : {exc}. "
                                      "Renvoie un plan JSON corrigé."}]
        plan_rows = [{"id": s.id, "tool": s.tool, "arguments": s.arguments,
                      "depends_on": s.depends_on} for s in plan]

        records, _ = execute_plan(plan, client=client)
        sessions: list[dict[str, Any]] = []
        for record in records:
            tools.append({"name": record["name"], "arguments": record["arguments"],
                          "status": record["status"], "result": record["result"],
                          "wave": record["wave"], "effect": record["effect"]})
            steps.append({"name": record["name"], "id": record["id"],
                          "wave": record["wave"], "status": record["status"]})
            if record["status"] == "pending_confirmation":
                sessions = record["result"]["sessions"]
        state = "pending_confirmation" if sessions else "completed"

        evidence = [{"id": r["id"], "tool": r["name"], "status": r["status"], "result": r["result"]}
                    for r in records]
        text = llm([
            {"role": "system", "content": SOLVER_PROMPT.format(today=today)},
            {"role": "user", "content": f"Demande : {user_message}\n\nPlan et preuves :\n"
             + json.dumps(evidence, ensure_ascii=False, indent=1)},
        ], "solver")
        if sessions:
            details = "\n".join(f"{s['title']} : {s['start']} → {s['end']}" for s in sessions)
            text += ("\n\nAperçu du calendrier :\n" + details +
                     "\nConfirmez explicitement pour exporter le fichier .ics.")

        result = PlannerResult(text, state, sessions, plan_rows, steps, tools, settings.model,
                               tokens[0] if usage_available else None,
                               tokens[1] if usage_available else None,
                               (perf_counter() - started) * 1000)
        journal.record(level=3, event="plan_execute", model=settings.model,
                       input_tokens=result.input_tokens, output_tokens=result.output_tokens,
                       latency_ms=result.latency_ms, status=state, steps=steps, tools=tools)
        return result
    except Exception:
        journal.record(level=3, event="plan_execute", model=settings.model,
                       input_tokens=tokens[0] if usage_available else None,
                       output_tokens=tokens[1] if usage_available else None,
                       latency_ms=(perf_counter() - started) * 1000,
                       status="failed", steps=steps, tools=tools)
        raise


def confirm_plan_calendar(result: PlannerResult, *, journal: JsonlJournal | None = None,
                          settings: Settings | None = None) -> PlannerResult:
    """Export a level 3 calendar preview after explicit user confirmation."""
    if result.state != "pending_confirmation" or not result.sessions:
        raise PermissionError("No planner calendar preview awaits confirmation")
    payload = create_calendar_ics(result.sessions, confirmed=True)
    journal = journal or JsonlJournal((settings or load_settings()).journal_path)
    journal.record(level=3, event="calendar_export", model=result.model,
                   input_tokens=0, output_tokens=0, latency_ms=0, status="confirmed",
                   steps=[{"name": "user_confirmation", "status": "confirmed"}],
                   tools=[{"name": "create_calendar_ics", "status": "succeeded",
                           "session_count": len(result.sessions)}])
    return PlannerResult(result.text, "confirmed", result.sessions, result.plan,
                         result.steps, result.tools, result.model,
                         result.input_tokens, result.output_tokens,
                         result.latency_ms, payload)

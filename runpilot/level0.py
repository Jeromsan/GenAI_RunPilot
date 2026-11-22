"""Level 0: a coaching response from an LLM without documents or tools."""

from dataclasses import dataclass
from time import perf_counter

from openai import APIError, OpenAI

from runpilot.config import Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.prompts import LEVEL_0_SYSTEM_PROMPT


@dataclass(frozen=True)
class GenerationResult:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float


def generate_response(
    user_message: str,
    *,
    settings: Settings | None = None,
    client: OpenAI | None = None,
    journal: JsonlJournal | None = None,
) -> GenerationResult:
    """Generate an N0 response and persist its execution metadata."""
    if not user_message.strip():
        raise ValueError("user_message must not be empty.")

    active_settings = settings or load_settings()
    active_client = client or OpenAI(
        api_key=active_settings.api_key,
        base_url=active_settings.base_url,
        timeout=active_settings.timeout_seconds,
    )
    active_journal = journal or JsonlJournal(active_settings.journal_path)

    started_at = perf_counter()
    try:
        completion = active_client.chat.completions.create(
            model=active_settings.model,
            messages=[
                {"role": "system", "content": LEVEL_0_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
        )
    except APIError:
        latency_ms = (perf_counter() - started_at) * 1000
        active_journal.record(
            level=0,
            event="generate_response",
            model=active_settings.model,
            input_tokens=None,
            output_tokens=None,
            latency_ms=latency_ms,
            status="failed",
            steps=[{"name": "generate_response", "status": "failed"}],
        )
        raise
    latency_ms = (perf_counter() - started_at) * 1000

    if not completion.choices:
        active_journal.record(
            level=0,
            event="generate_response",
            model=active_settings.model,
            input_tokens=None,
            output_tokens=None,
            latency_ms=latency_ms,
            status="failed",
            steps=[{"name": "generate_response", "status": "failed"}],
        )
        raise RuntimeError("The model returned no response choices.")

    text = completion.choices[0].message.content
    if not isinstance(text, str) or not text.strip():
        active_journal.record(
            level=0,
            event="generate_response",
            model=active_settings.model,
            input_tokens=None,
            output_tokens=None,
            latency_ms=latency_ms,
            status="failed",
            steps=[{"name": "generate_response", "status": "failed"}],
        )
        raise RuntimeError("The model returned an empty response.")

    usage = completion.usage
    input_tokens = usage.prompt_tokens if usage is not None else None
    output_tokens = usage.completion_tokens if usage is not None else None
    active_journal.record(
        level=0,
        event="generate_response",
        model=active_settings.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        steps=[{"name": "generate_response", "status": "succeeded"}],
    )
    return GenerationResult(
        text=text,
        model=active_settings.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
    )

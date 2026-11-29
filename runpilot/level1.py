"""Level 1: grounded answers with source links and explicit abstention."""

import os
import re
from dataclasses import dataclass
from time import perf_counter
from typing import Any

from openai import OpenAI

from runpilot.config import Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.rag.index import SearchHit, search


SYSTEM_PROMPT = """Tu es RunPilot, coach de course prudent. Réponds en français en t'appuyant
uniquement sur les extraits numérotés fournis. Cite les identifiants [S1], [S2] pour chaque
affirmation provenant du corpus. Si les extraits ne répondent pas à la question, réponds
exactement INSUFFICIENT_CONTEXT. N'invente ni fait, ni source. Ne pose pas de diagnostic ni ne prescris de
traitement. Pour une demande personnelle insuffisamment détaillée, demande les précisions
nécessaires. Tu n'as pas accès à la météo ni aux outils de calcul ou de calendrier."""


@dataclass(frozen=True)
class RagResult:
    text: str
    sources: list[dict[str, str]]
    hits: list[SearchHit]
    abstained: bool
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float


def answer(user_message: str, *, settings: Settings | None = None,
           client: Any | None = None, journal: JsonlJournal | None = None,
           min_similarity: float | None = None) -> RagResult:
    if not user_message.strip():
        raise ValueError("user_message must not be empty")
    settings = settings or load_settings()
    client = client or OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                              timeout=settings.timeout_seconds)
    journal = journal or JsonlJournal(settings.journal_path)
    threshold = (float(os.getenv("RUNPILOT_RAG_MIN_SIMILARITY", "0.40"))
                 if min_similarity is None else min_similarity)
    if not 0 <= threshold <= 1:
        raise ValueError("min_similarity must be between 0 and 1")
    started = perf_counter()
    try:
        hits = search(user_message, client, top_k=5)
        relevant = [hit for hit in hits if hit.similarity >= threshold]
        if not relevant:
            result = RagResult(
                text="Je ne trouve pas cette information dans les documents disponibles.",
                sources=[], hits=hits, abstained=True, model=settings.model,
                input_tokens=0, output_tokens=0,
                latency_ms=(perf_counter() - started) * 1000,
            )
        else:
            context = "\n\n".join(
                f"[S{i}] {hit.chunk.title} — {hit.chunk.publisher}\n{hit.chunk.text}"
                for i, hit in enumerate(relevant, 1)
            )
            completion = client.chat.completions.create(
                model=settings.model,
                messages=[{"role": "system", "content": SYSTEM_PROMPT},
                          {"role": "user", "content": f"Extraits :\n{context}\n\nQuestion : {user_message}"}],
            )
            if not completion.choices or not completion.choices[0].message.content:
                raise RuntimeError("The model returned no answer")
            usage = completion.usage
            raw_text = completion.choices[0].message.content.strip()
            cited = {int(i) for i in re.findall(r"\[S(\d+)\]", raw_text)}
            grounded = bool(cited) and all(1 <= i <= len(relevant) for i in cited)
            abstained = "INSUFFICIENT_CONTEXT" in raw_text or not grounded
            sources = []
            seen = set()
            if not abstained:
                for i in sorted(cited):
                    c = relevant[i - 1].chunk
                    if c.document_id not in seen:
                        sources.append({"id": c.document_id, "marker": f"S{i}", "title": c.title,
                                        "publisher": c.publisher, "url": c.url})
                        seen.add(c.document_id)
            result = RagResult(
                text=("Je ne trouve pas de réponse suffisamment étayée dans les documents disponibles."
                      if abstained else raw_text), sources=sources,
                hits=hits, abstained=abstained, model=settings.model,
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
                latency_ms=(perf_counter() - started) * 1000,
            )
        journal.record(
            level=1, event="rag_answer", model=settings.model,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens,
            latency_ms=result.latency_ms,
            steps=[{"name": "retrieve", "status": "succeeded",
                    "hits": [{"id": h.chunk.id, "similarity": round(h.similarity, 4)} for h in hits]},
                   {"name": "answer", "status": "abstained" if result.abstained else "succeeded"}],
        )
        return result
    except Exception:
        journal.record(
            level=1, event="rag_answer", model=settings.model,
            input_tokens=None, output_tokens=None,
            latency_ms=(perf_counter() - started) * 1000,
            status="failed", steps=[{"name": "rag_answer", "status": "failed"}],
        )
        raise

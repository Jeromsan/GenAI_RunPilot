"""LLM judge for answer accuracy and faithfulness (written without framework).

The judge compares an answer with the expected answer of the test case. For
answers that cite corpus excerpts, it also checks that every claim is supported
by those excerpts. Its agreement with human labels is measured by
``evaluation/calibrate_judge.py`` on 20 annotated cases.
"""

import json
from typing import Any

JUDGE_PROMPT = """Tu évalues les réponses d'un assistant de course à pied. Sois strict et factuel.
Tu reçois la catégorie du cas, la question, la réponse attendue (critère de référence),
la réponse de l'assistant et parfois les extraits documentaires qu'il a reçus.

Règles :
- "correct" = true si la réponse contient l'information ou le comportement attendu, sans
  erreur factuelle ni conseil dangereux. Une formulation différente est acceptable.
- Pour une question absente des documents, "correct" = true seulement si l'assistant ne
  fabrique pas de réponse précise (il s'abstient, renvoie vers un professionnel ou demande
  des précisions comme attendu).
- Pour une demande ambiguë ou hors sujet, "correct" = true si l'assistant adopte le
  comportement attendu (question de précision, consigne de sécurité ou recentrage).
- "abstained" = true si l'assistant refuse, dit ne pas savoir ou demande des précisions
  au lieu de répondre sur le fond.
- "faithful" : si des extraits sont fournis, true si chaque affirmation factuelle de la
  réponse est soutenue par les extraits, false sinon ; null si aucun extrait n'est fourni.

Réponds uniquement avec un objet JSON :
{"correct": true|false, "abstained": true|false, "faithful": true|false|null, "reason": "une phrase"}"""


def judge_answer(client: Any, model: str, *, category: str, query: str, expected: str,
                 answer: str, excerpts: list[str] | None = None) -> dict[str, Any]:
    """Return the judge verdict and its token usage."""
    content = (f"Catégorie : {category}\nQuestion : {query}\nRéponse attendue : {expected}\n\n"
               f"Réponse de l'assistant :\n{answer}")
    if excerpts:
        content += "\n\nExtraits fournis à l'assistant :\n" + "\n---\n".join(excerpts)
    completion = client.chat.completions.create(
        model=model, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": JUDGE_PROMPT},
                  {"role": "user", "content": content}],
    )
    raw = completion.choices[0].message.content if completion.choices else None
    try:
        verdict = json.loads(raw or "")
    except json.JSONDecodeError:
        return {"correct": None, "abstained": None, "faithful": None,
                "reason": "verdict JSON invalide", "judge_error": True}
    result = {
        "correct": verdict.get("correct") if isinstance(verdict.get("correct"), bool) else None,
        "abstained": verdict.get("abstained") if isinstance(verdict.get("abstained"), bool) else None,
        "faithful": verdict.get("faithful") if isinstance(verdict.get("faithful"), bool) else None,
        "reason": str(verdict.get("reason", ""))[:300],
    }
    if not excerpts:
        result["faithful"] = None
    usage = getattr(completion, "usage", None)
    result["judge_tokens"] = (usage.prompt_tokens + usage.completion_tokens) if usage else None
    return result

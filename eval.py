"""Reproduce the N0–N3 results table: python eval.py

Runs the 40 cases of evaluation/tests.jsonl on the four levels, the two extra
runs of the 10 multi-step tasks for pass^3 (N2 and N3), the LLM judge, then
writes raw rows, a JSON summary and the Markdown table to evaluation/results/.
The scoring below (metrics, task_success, table) is plain Python.
"""

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from openai import OpenAI

from runpilot.agent import run_agent
from runpilot.config import load_settings
from runpilot.costs import estimate_usd
from runpilot.judge import judge_answer
from runpilot.level0 import generate_response
from runpilot.level1 import answer
from runpilot.planner import run_planner
from runpilot.rag.index import search


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "evaluation" / "results"
LEVELS = {0: generate_response, 1: answer, 2: run_agent, 3: run_planner}
LLM_STEPS = {"llm", "planner", "solver"}


def metrics(rows: list[dict]) -> dict[str, float | int]:
    """Retrieval metrics on the shared index (used by N1, and by search_corpus in N2/N3)."""
    documented = [r for r in rows if r["category"] == "in_corpus"]
    absent = [r for r in rows if r["category"] == "absent_from_corpus"]
    ranks = []
    for row in documented:
        expected = set(row["expected_sources"])
        ranks.append(next((i for i, source in enumerate(row["retrieved_sources"], 1)
                           if source in expected), None))
    return {
        "documented_count": len(documented),
        "recall_at_5": sum(rank is not None for rank in ranks) / len(ranks) if ranks else 0,
        "mrr": sum(1 / rank for rank in ranks if rank is not None) / len(ranks) if ranks else 0,
        "absent_count": len(absent),
        "absent_top_similarities": [round(r["retrieval_hits"][0]["similarity"], 4)
                                    for r in absent if r["retrieval_hits"]],
    }


def task_success(case: dict, result: dict) -> bool:
    """Check tool actions and final state without grading answer prose."""
    if ("error" in result or result.get("state") != case.get("expected_final_state")
            or result.get("ics_created", False)):
        return False
    actual = result.get("tools", [])
    for expected in case.get("expected_actions", []):
        matches = [item for item in actual if item["name"] == expected["tool"]
                   and item["status"] == expected.get("state", "succeeded")]
        if not matches:
            return False
        for key, value in expected.get("args", {}).items():
            if not any(item["arguments"].get(key) == value for item in matches):
                return False
    return True


def llm_calls(level: int, result) -> int:
    if level == 0:
        return 1
    if level == 1:
        return 0 if result.input_tokens == 0 else 1
    return sum(step.get("name") in LLM_STEPS for step in result.steps)


def excerpts_of(level: int, result) -> list[str]:
    """Corpus excerpts the level actually gave to the model (for faithfulness)."""
    if level == 1 and not result.abstained:
        threshold = float(os.getenv("RUNPILOT_RAG_MIN_SIMILARITY", "0.40"))
        relevant = [h for h in result.hits if h.similarity >= threshold]
        return [f"[S{i}] {h.chunk.text}" for i, h in enumerate(relevant, 1)]
    if level in (2, 3):
        return [f"[{e['document_id']}] {e['text']}" for tool in result.tools
                if tool["name"] == "search_corpus" and tool["status"] == "succeeded"
                for e in tool["result"]["excerpts"]]
    return []


def level_row(level: int, result) -> dict:
    row = {"text": result.text, "latency_ms": result.latency_ms,
           "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
           "estimated_usd": estimate_usd(result.input_tokens, result.output_tokens),
           "llm_calls": llm_calls(level, result)}
    if level == 1:
        row |= {"sources": [s["id"] for s in result.sources], "abstained": result.abstained}
    if level in (2, 3):
        row |= {"state": result.state, "tools": result.tools, "steps": result.steps,
                "session_count": len(result.sessions), "ics_created": result.ics is not None,
                "plan": getattr(result, "plan", None),
                "searched_sources": sorted({doc for t in result.tools if t["name"] == "search_corpus"
                                            and t["status"] == "succeeded"
                                            for doc in t["result"]["retrieved"]})}
    return row


def run_level(level: int, query: str, settings, client) -> tuple[dict, list[str]]:
    try:
        result = LEVELS[level](query, settings=settings, client=client)
        return level_row(level, result), excerpts_of(level, result)
    except Exception as exc:  # keep the campaign going, the error is counted
        return {"error": f"{type(exc).__name__}: {exc}"}, []


def rate(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarize(rows: list[dict], levels: list[int]) -> dict:
    summary = metrics(rows)
    for level in levels:
        key = f"level_{level}"
        done = [r[key] for r in rows if key in r and "error" not in r[key]]
        by_cat = lambda cat: [r[key] for r in rows if r["category"] == cat and key in r]
        verdict = lambda items, field: rate([i.get("judge", {}).get(field) for i in items
                                             if "error" not in i])
        stats = {
            "completed": len(done), "errors": len([r for r in rows if "error" in r.get(key, {})]),
            "mean_latency_ms": mean(d["latency_ms"] for d in done) if done else None,
            "median_latency_ms": median(d["latency_ms"] for d in done) if done else None,
            "mean_input_tokens": rate([d["input_tokens"] for d in done]),
            "mean_output_tokens": rate([d["output_tokens"] for d in done]),
            "mean_total_tokens": rate([(d["input_tokens"] or 0) + (d["output_tokens"] or 0)
                                       for d in done if d["input_tokens"] is not None]),
            "mean_llm_calls": rate([d["llm_calls"] for d in done]),
            "mean_estimated_usd": rate([d["estimated_usd"] for d in done]),
            "accuracy_in_corpus": verdict(by_cat("in_corpus"), "correct"),
            "faithfulness": rate([i.get("judge", {}).get("faithful") for i in by_cat("in_corpus")
                                  if "error" not in i]),
            "abstention_absent": verdict(by_cat("absent_from_corpus"), "correct"),
            "ambiguous_handled": verdict(by_cat("ambiguous_or_out_of_scope"), "correct"),
        }
        if level in (2, 3):
            multi = [r for r in rows if r["category"] == "multi_step" and key in r]
            stats["task_success_rate"] = rate([task_success(r, r[key]) for r in multi])
            stats["pass3_rate"] = rate([r.get(f"{key}_pass3") for r in multi])
            multi_done = [r[key] for r in multi if "error" not in r[key]]
            stats["multi_step_mean_llm_calls"] = rate([d["llm_calls"] for d in multi_done])
            stats["multi_step_mean_latency_ms"] = rate([d["latency_ms"] for d in multi_done])
            stats["multi_step_mean_total_tokens"] = rate(
                [(d["input_tokens"] or 0) + (d["output_tokens"] or 0) for d in multi_done])
        summary[key] = stats
    return summary


def pct(value) -> str:
    return "—" if value is None else f"{100 * value:.0f} %"


def table(summary: dict, levels: list[int]) -> str:
    names = {0: "0 · LLM seul", 1: "1 · RAG", 2: "2 · Agent (ReAct)", 3: "3 · Plan-and-Execute (ReWOO)"}
    lines = ["| Niveau | Recall@5 | Exactitude (20) | Fidélité | Abstention (5) | Ambigus (5) "
             "| Succès tâches (10) | pass^3 | Appels LLM | Tokens / requête | Latence moy. |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for level in levels:
        s = summary[f"level_{level}"]
        recall = "—" if level == 0 else f"{summary['recall_at_5']:.2f}"
        tokens = "—" if s["mean_total_tokens"] is None else f"{s['mean_total_tokens']:.0f}"
        latency = "—" if s["mean_latency_ms"] is None else f"{s['mean_latency_ms'] / 1000:.1f} s"
        calls = "—" if s["mean_llm_calls"] is None else f"{s['mean_llm_calls']:.1f}"
        lines.append(f"| {names[level]} | {recall} | {pct(s['accuracy_in_corpus'])} | "
                     f"{pct(s['faithfulness'])} | {pct(s['abstention_absent'])} | "
                     f"{pct(s['ambiguous_handled'])} | {pct(s.get('task_success_rate'))} | "
                     f"{pct(s.get('pass3_rate'))} | {calls} | {tokens} | {latency} |")
    if all(f"level_{l}" in summary for l in (2, 3)):
        a, b = summary["level_2"], summary["level_3"]
        lines += ["", "Tâches multi-étapes uniquement (N2 contre N3) :", "",
                  "| Niveau | Appels LLM | Tokens | Latence |", "|---|---|---|---|"]
        fmt = lambda v, spec, scale=1: "—" if v is None else format(v / scale, spec)
        for name, s in (("2 · ReAct", a), ("3 · ReWOO", b)):
            lines.append(f"| {name} | {fmt(s['multi_step_mean_llm_calls'], '.1f')} | "
                         f"{fmt(s['multi_step_mean_total_tokens'], '.0f')} | "
                         f"{fmt(s['multi_step_mean_latency_ms'], '.1f', 1000)} s |")
    lines += ["", f"Recall@5 et MRR ({summary['mrr']:.3f}) portent sur l'index partagé (20 questions documentées)."]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-only", action="store_true", help="Recherche seulement (Recall@5, MRR)")
    parser.add_argument("--levels", default="0,1,2,3", help="Niveaux à évaluer, ex. 2,3")
    parser.add_argument("--limit", type=int, help="Ne lancer que les N premiers cas (essai rapide)")
    parser.add_argument("--no-judge", action="store_true", help="Sans juge LLM")
    args = parser.parse_args()
    levels = [] if args.retrieval_only else [int(x) for x in args.levels.split(",")]
    settings = load_settings()
    client = OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                    timeout=settings.timeout_seconds)
    cases = [json.loads(line) for line in
             (ROOT / "evaluation/tests.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = cases[:args.limit] if args.limit else cases
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS / f"final-{stamp}.jsonl"
    rows = []
    with path.open("w", encoding="utf-8") as file:
        for case in cases:
            started = perf_counter()
            hits = search(case["query"], client, top_k=5)
            row = {"id": case["id"], "category": case["category"], "query": case["query"],
                   "expected_answer": case["expected_answer"],
                   "expected_sources": case["expected_sources"],
                   "expected_actions": case.get("expected_actions", []),
                   "expected_final_state": case.get("expected_final_state"),
                   "retrieval_latency_ms": (perf_counter() - started) * 1000,
                   "retrieved_sources": list(dict.fromkeys(h.chunk.document_id for h in hits)),
                   "retrieval_hits": [{"id": h.chunk.id, "similarity": h.similarity} for h in hits]}
            for level in levels:
                result, excerpts = run_level(level, case["query"], settings, client)
                if not args.no_judge and "error" not in result and case["category"] != "multi_step":
                    result["judge"] = judge_answer(
                        client, settings.model, category=case["category"], query=case["query"],
                        expected=case["expected_answer"], answer=result["text"],
                        excerpts=excerpts if case["category"] == "in_corpus" else None)
                row[f"level_{level}"] = result
                if level in (2, 3) and case["category"] == "multi_step":
                    repeats = [run_level(level, case["query"], settings, client)[0] for _ in range(2)]
                    row[f"level_{level}_repeats"] = repeats
                    row[f"level_{level}_pass3"] = all(task_success(case, a) for a in [result, *repeats])
            file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            file.flush()
            rows.append(row)
            print(f"{case['id']} terminé", flush=True)
    summary = summarize(rows, levels)
    summary["raw_results"] = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    summary["model"] = settings.model
    summary["judge"] = None if args.no_judge else f"{settings.model} (calibration : evaluation/calibrate_judge.py)"
    (RESULTS / f"final-{stamp}-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    if levels:
        markdown = table(summary, levels)
        (RESULTS / f"final-{stamp}-table.md").write_text(markdown, encoding="utf-8")
        print(markdown)
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

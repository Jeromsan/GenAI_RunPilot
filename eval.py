"""Run retrieval and N0/N1/N2 evaluation: python eval.py."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from openai import OpenAI

from runpilot.agent import run_agent
from runpilot.config import load_settings
from runpilot.costs import estimate_usd
from runpilot.level0 import generate_response
from runpilot.level1 import answer
from runpilot.planner import run_planner
from runpilot.rag.index import search


ROOT = Path(__file__).resolve().parent


def metrics(rows: list[dict]) -> dict[str, float | int]:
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
        "rag_abstention_rate": (sum(r.get("level_1", {}).get("abstained", False) for r in absent) / len(absent)
                                if absent and all("level_1" in r for r in absent) else None),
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


def agent_row(result) -> dict:
    return {"text": result.text, "state": result.state, "latency_ms": result.latency_ms,
            "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
            "estimated_usd": estimate_usd(result.input_tokens, result.output_tokens),
            "tools": result.tools, "steps": result.steps,
            "session_count": len(result.sessions), "ics_created": result.ics is not None,
            "plan": getattr(result, "plan", None)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-only", action="store_true", help="Skip chat completions")
    args = parser.parse_args()
    settings = load_settings()
    client = OpenAI(api_key=settings.api_key, base_url=settings.base_url,
                    timeout=settings.timeout_seconds)
    cases = [json.loads(line) for line in (ROOT / "evaluation/tests.jsonl").read_text(encoding="utf-8").splitlines()]
    output = ROOT / "results"
    output.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = output / f"week4-{stamp}.jsonl"
    rows = []
    with path.open("w", encoding="utf-8") as file:
        for case in cases:
            started = perf_counter()
            hits = search(case["query"], client, top_k=5)
            row = {"id": case["id"], "category": case["category"],
                   "query": case["query"], "expected_answer": case["expected_answer"],
                   "expected_sources": case["expected_sources"],
                   "expected_actions": case.get("expected_actions", []),
                   "expected_final_state": case.get("expected_final_state"),
                   "retrieval_latency_ms": (perf_counter() - started) * 1000,
                   "retrieved_sources": list(dict.fromkeys(hit.chunk.document_id for hit in hits)),
                   "retrieval_hits": [{"id": hit.chunk.id, "similarity": hit.similarity} for hit in hits]}
            if not args.retrieval_only:
                for level, run in ((0, generate_response), (1, answer),
                                   (2, run_agent), (3, run_planner)):
                    try:
                        result = run(case["query"], settings=settings, client=client)
                        row[f"level_{level}"] = agent_row(result) if level in (2, 3) else {
                            "text": result.text, "latency_ms": result.latency_ms,
                            "input_tokens": result.input_tokens,
                            "output_tokens": result.output_tokens,
                            "estimated_usd": estimate_usd(result.input_tokens, result.output_tokens),
                            "sources": [source["id"] for source in getattr(result, "sources", [])],
                            "abstained": getattr(result, "abstained", None),
                        }
                    except Exception as exc:
                        row[f"level_{level}"] = {"error": str(exc)}
                if case["category"] == "multi_step":
                    attempts = [row["level_2"]]
                    for _ in range(2):
                        try:
                            attempts.append(agent_row(run_agent(case["query"], settings=settings, client=client)))
                        except Exception as exc:
                            attempts.append({"error": str(exc)})
                    row["level_2_repeats"] = attempts[1:]
                    row["level_2_pass3"] = all(task_success(case, attempt) for attempt in attempts)
                    planner_attempts = [row["level_3"]]
                    for _ in range(2):
                        try:
                            planner_attempts.append(
                                agent_row(run_planner(case["query"], settings=settings,
                                                      client=client))
                            )
                        except Exception as exc:
                            planner_attempts.append({"error": str(exc)})
                    row["level_3_repeats"] = planner_attempts[1:]
                    row["level_3_pass3"] = all(
                        task_success(case, attempt) for attempt in planner_attempts
                    )
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"{case['id']} terminé")
    summary = metrics(rows)
    if not args.retrieval_only:
        for level in (0, 1, 2, 3):
            completed = [r[f"level_{level}"] for r in rows if "error" not in r[f"level_{level}"]]
            summary[f"level_{level}"] = {
                "completed": len(completed), "errors": len(rows) - len(completed),
                "mean_latency_ms": sum(r["latency_ms"] for r in completed) / len(completed) if completed else None,
                "mean_input_tokens": sum(r["input_tokens"] or 0 for r in completed) / len(completed) if completed else None,
                "mean_output_tokens": sum(r["output_tokens"] or 0 for r in completed) / len(completed) if completed else None,
            }
        multi = [r for r in rows if r["category"] == "multi_step"]
        summary["level_2"]["task_success_rate"] = (sum(task_success(r, r["level_2"]) for r in multi) / len(multi)
                                                       if multi else None)
        summary["level_2"]["pass3_rate"] = (sum(r["level_2_pass3"] for r in multi) / len(multi)
                                              if multi else None)
        summary["level_3"]["task_success_rate"] = (
            sum(task_success(r, r["level_3"]) for r in multi) / len(multi)
            if multi else None
        )
        summary["level_3"]["pass3_rate"] = (
            sum(r["level_3_pass3"] for r in multi) / len(multi)
            if multi else None
        )
    summary["raw_results"] = str(path)
    summary["answer_quality"] = "manual_review_required"
    summary_path = output / f"week4-{stamp}-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

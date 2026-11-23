"""Run week-2 retrieval and N0/N1 evaluation: python eval.py."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from openai import OpenAI

from runpilot.config import load_settings
from runpilot.costs import estimate_usd
from runpilot.level0 import generate_response
from runpilot.level1 import answer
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
    path = output / f"week2-{stamp}.jsonl"
    rows = []
    with path.open("w", encoding="utf-8") as file:
        for case in cases:
            started = perf_counter()
            hits = search(case["query"], client, top_k=5)
            row = {"id": case["id"], "category": case["category"],
                   "query": case["query"], "expected_answer": case["expected_answer"],
                   "expected_sources": case["expected_sources"],
                   "retrieval_latency_ms": (perf_counter() - started) * 1000,
                   "retrieved_sources": list(dict.fromkeys(hit.chunk.document_id for hit in hits)),
                   "retrieval_hits": [{"id": hit.chunk.id, "similarity": hit.similarity} for hit in hits]}
            if not args.retrieval_only:
                for level, run in ((0, generate_response), (1, answer)):
                    try:
                        result = run(case["query"], settings=settings, client=client)
                        row[f"level_{level}"] = {
                            "text": result.text, "latency_ms": result.latency_ms,
                            "input_tokens": result.input_tokens,
                            "output_tokens": result.output_tokens,
                            "estimated_usd": estimate_usd(result.input_tokens, result.output_tokens),
                            "sources": [source["id"] for source in getattr(result, "sources", [])],
                            "abstained": getattr(result, "abstained", None),
                        }
                    except Exception as exc:
                        row[f"level_{level}"] = {"error": str(exc)}
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"{case['id']} terminé")
    summary = metrics(rows)
    if not args.retrieval_only:
        for level in (0, 1):
            completed = [r[f"level_{level}"] for r in rows if "error" not in r[f"level_{level}"]]
            summary[f"level_{level}"] = {
                "completed": len(completed), "errors": len(rows) - len(completed),
                "mean_latency_ms": sum(r["latency_ms"] for r in completed) / len(completed) if completed else None,
                "mean_input_tokens": sum(r["input_tokens"] or 0 for r in completed) / len(completed) if completed else None,
                "mean_output_tokens": sum(r["output_tokens"] or 0 for r in completed) / len(completed) if completed else None,
            }
    summary["raw_results"] = str(path)
    summary["answer_quality"] = "manual_review_required"
    summary_path = output / f"week2-{stamp}-summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

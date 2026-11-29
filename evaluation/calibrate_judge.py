"""Calibrate the LLM judge against 20 human-annotated answers.

1. Create the annotation file from a campaign (20 answers, fixed seed):
       python evaluation/calibrate_judge.py --make-template evaluation/results/final-XXXX.jsonl
2. Open evaluation/judge_annotations.jsonl and replace each "human_correct": null
   by true or false (your own reading, without looking at "judge_correct").
3. Measure the agreement:
       python evaluation/calibrate_judge.py
"""

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS = ROOT / "evaluation" / "judge_annotations.jsonl"


def make_template(results_path: Path, size: int = 20, seed: int = 7) -> None:
    rows = [json.loads(l) for l in results_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    candidates = [(row, level) for row in rows if row["category"] != "multi_step"
                  for level in range(4)
                  if "judge" in row.get(f"level_{level}", {})]
    random.Random(seed).shuffle(candidates)
    # keep the categories balanced: ~12 documented, 4 absent, 4 ambiguous
    quota = {"in_corpus": 12, "absent_from_corpus": 4, "ambiguous_or_out_of_scope": 4}
    picked = []
    for row, level in candidates:
        if quota.get(row["category"], 0) > 0 and len(picked) < size:
            quota[row["category"]] -= 1
            picked.append({"id": row["id"], "level": level, "category": row["category"],
                           "query": row["query"], "expected_answer": row["expected_answer"],
                           "answer": row[f"level_{level}"]["text"],
                           "judge_correct": row[f"level_{level}"]["judge"]["correct"],
                           "human_correct": None})
    ANNOTATIONS.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in picked),
                           encoding="utf-8")
    print(f"{len(picked)} réponses à annoter dans {ANNOTATIONS.relative_to(ROOT)}")


def agreement(items: list[dict]) -> dict:
    pairs = [(i["human_correct"], i["judge_correct"]) for i in items
             if isinstance(i["human_correct"], bool) and isinstance(i["judge_correct"], bool)]
    if not pairs:
        raise SystemExit("Aucune annotation humaine : remplissez human_correct (true/false).")
    n = len(pairs)
    observed = sum(h == j for h, j in pairs) / n
    p_h = sum(h for h, _ in pairs) / n
    p_j = sum(j for _, j in pairs) / n
    expected = p_h * p_j + (1 - p_h) * (1 - p_j)
    kappa = (observed - expected) / (1 - expected) if expected < 1 else 1.0
    return {"annotated": n, "agreement": round(observed, 3), "cohen_kappa": round(kappa, 3),
            "judge_too_lenient": sum(j and not h for h, j in pairs),
            "judge_too_strict": sum(h and not j for h, j in pairs)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--make-template", type=Path, help="Fichier final-*.jsonl d'une campagne")
    args = parser.parse_args()
    if args.make_template:
        make_template(args.make_template)
        return
    items = [json.loads(l) for l in ANNOTATIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    result = agreement(items)
    (ROOT / "evaluation" / "results" / "judge_calibration.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    json.dump(result, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()

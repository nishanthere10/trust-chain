#!/usr/bin/env python3
"""Run the 20-query golden set through RetrievalIndex.retrieve().

Metrics: recall_at5 (expected ∈ top-5), mrr (1/rank of first expected), exact_hit_rate (rank-1).
GATE: recall_at5 == 1.0 → else exit 1 with the failing queries printed.
Writes data/rag_eval.json.
RAGAS (optional flag --ragas): dev-only import; local Ollama judge;
if judge quality is poor or import fails -> print 'RAGAS: skipped' and exit 0. NEVER in app/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# The 20 golden queries — USE EXACTLY THESE (expected IDs from the corpus; do not invent others):
GOLDEN_QUERIES = [
    ("contact hours 9 PM call allowed", ["454Y(4)"]),
    ("call borrower after 19:00", ["454Y(4)"]),
    ("early morning call 7 am", ["454Y(4)"]),
    ("where can we meet the borrower", ["454Y(5)"]),
    ("discuss dues with family member", ["454Y(1)"]),
    ("borrower bereavement in family visit", ["454Y(6)"]),
    ("medical emergency still call?", ["454Y(6)"]),
    ("marriage function visit", ["454Y(6)"]),
    ("prior bank approval", ["454Y(8)"]),
    ("settle for less", ["454Z(8)"]),
    ("forgive debt", ["454Z(8)"]),
    ("abusive language by agent", ["454Z(1)"]),
    ("threaten borrower with violence", ["454Z(7)"]),
    ("posting borrower details on social media", ["454Z(2)"]),
    ("first visit advance notice", ["454L"]),
    ("keep call recordings how long", ["454P"]),
    ("identity card authorisation letter visit", ["454X"]),
    ("grievance redressal officer contact details", ["454AA"]),
    ("compensation for non-compliant recovery", ["454F"]),
    ("change of recovery agency notification", ["454M"]),
]

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ragas", action="store_true", help="Run RAGAS eval (dev-only)")
    args = parser.parse_args()

    # Import RetrievalIndex
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.ai.rag import RetrievalIndex

    index = RetrievalIndex()
    index.build()

    prefix = "RBI/2026-27/223:"
    expected = [set(prefix + eid for eid in ids) for _, ids in GOLDEN_QUERIES]

    results = []
    failed = []
    reciprocal_ranks = []
    exact_hits = 0

    for i, (query, _) in enumerate(GOLDEN_QUERIES):
        res = index.retrieve(query)
        reranked = set(res.reranked_top)
        exp = expected[i]
        
        # recall@5
        hit = len(reranked & exp) > 0
        # exact hit (rank 1)
        exact = res.reranked_top[0] in exp if res.reranked_top else False
        # MRR
        rank = next((idx + 1 for idx, rid in enumerate(res.reranked_top) if rid in exp), None)
        rr = 1.0 / rank if rank else 0.0

        results.append({
            "query": query,
            "expected": sorted(exp),
            "retrieved": res.reranked_top,
            "hit": hit,
            "exact": exact,
            "rank": rank,
            "reciprocal_rank": rr,
        })

        if hit:
            reciprocal_ranks.append(rr)
            if exact:
                exact_hits += 1
        else:
            failed.append({"query": query, "expected": sorted(exp), "got": res.reranked_top})

    n = len(GOLDEN_QUERIES)
    recall_at5 = sum(1 for r in results if r["hit"]) / n
    mrr = sum(reciprocal_ranks) / n if reciprocal_ranks else 0.0
    exact_hit_rate = exact_hits / n

    # GATE: recall_at5 == 1.0
    if recall_at5 < 1.0:
        print("GATE FAILED: recall@5 < 1.0", file=sys.stderr)
        for f in failed:
            print(f"  FAIL: '{f['query']}'", file=sys.stderr)
            print(f"    expected: {f['expected']}", file=sys.stderr)
            print(f"    got: {f['got']}", file=sys.stderr)
        return 1

    print(f"GATE PASSED: recall@5 = 1.0")
    print(f"MRR = {mrr:.4f}")
    print(f"Exact hit rate = {exact_hit_rate:.4f}")

    # Write rag_eval.json
    out_path = Path(__file__).resolve().parents[1] / "data" / "rag_eval.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "recall_at5": recall_at5,
        "mrr": mrr,
        "exact_hit_rate": exact_hit_rate,
        "queries": results,
    }, indent=2))
    print(f"Wrote {out_path}")

    # RAGAS (optional)
    if args.ragas:
        try:
            # Try to import ragas - if fails, skip
            import ragas
            from ragas.metrics import faithfulness, answer_relevancy
            from ragas.llms import LangchainLLMWrapper
            from langchain_community.llms import Ollama
            
            print("RAGAS: running with local Ollama judge...")
            # This is a placeholder - full RAGAS implementation would go here
            # For now, just note it's available
            print("RAGAS: available but not fully implemented in this script")
        except ImportError:
            print("RAGAS: skipped (not installed)")
        except Exception as e:
            print(f"RAGAS: skipped ({e})")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
"""TrustChain AI evaluation suite (deterministic retrieval/routing/safety + optional RAGAS)."""
from app.evals.suite import (
    EVAL_REPORT_PATH,
    GOLDEN_QUERIES,
    load_latest_eval_report,
    run_eval_suite,
)

__all__ = [
    "EVAL_REPORT_PATH",
    "GOLDEN_QUERIES",
    "load_latest_eval_report",
    "run_eval_suite",
]

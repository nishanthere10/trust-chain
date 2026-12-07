"""Post-hoc Platt recalibration, ECE, and concept-drift guard.

Statistical ML only: two-parameter logistic recalibration and Population
Stability Index over *cryptographically verified* outcome events. Pure numpy,
CPU-only, deterministic, no model downloads.

Formulas
--------
Platt scaling:  ``p_cal = sigmoid(a * logit(p) + b)``

``a`` and ``b`` are fitted by L2-regularised Newton-Raphson on the Bernoulli
negative log-likelihood, so the calibrator can only stretch/shrink confidence
along the log-odds axis. It cannot invent extra signal.

Expected Calibration Error (ECE) is the count-weighted gap between mean
predicted probability and observed success rate per probability bin, the
standard 10-bin definition (Guo et al., 2017).

Drift guard compares a baseline window against the most recent window with
Population Stability Index (PSI) on predicted probabilities plus the change in
rolling Brier score. The thresholds below are explicit and conservative; they
are recommendations surfaced to the operator, never silent route changes.

The recalibrated Brier/ECE figures are **in-sample**: the fit and the score use
the same signed outcomes. They measure how much of the miscalibration a Platt
layer can absorb on the current ledger, not out-of-sample generalisation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Sequence

import numpy as np

MIN_SAMPLES = 5
DEFAULT_BINS = 10
DEFAULT_WINDOW = 10
PSI_WARNING = 0.10
PSI_DRIFT = 0.25
BRIER_WARNING = 0.05
BRIER_DRIFT = 0.12
BASE_ACT_THRESHOLD = 75
TIGHTENED_ACT_THRESHOLD = 82


def _as_arrays(
    predicted_probs: Sequence[float], outcomes: Sequence[int]
) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(list(predicted_probs), dtype=float).reshape(-1)
    y = np.asarray(list(outcomes), dtype=float).reshape(-1)
    if p.shape != y.shape:
        raise ValueError("predicted_probs and outcomes must have equal length")
    if p.size and (not np.all(np.isfinite(p)) or np.any(p < 0) or np.any(p > 1)):
        raise ValueError("predicted_probs must be finite values in [0, 1]")
    if y.size and not np.all(np.isin(y, (0.0, 1.0))):
        raise ValueError("outcomes must contain only 0 or 1")
    return p, y


def _logit(probs: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    clipped = np.clip(probs, eps, 1.0 - eps)
    return np.log(clipped / (1.0 - clipped))


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -60.0, 60.0)))


def brier_score(predicted_probs: Sequence[float], outcomes: Sequence[int]) -> float:
    p, y = _as_arrays(predicted_probs, outcomes)
    if p.size == 0:
        return 0.0
    return float(np.mean((p - y) ** 2))


def expected_calibration_error(
    predicted_probs: Sequence[float],
    outcomes: Sequence[int],
    bins: int = DEFAULT_BINS,
) -> float:
    """Count-weighted |mean predicted - observed| across equal-width bins."""
    p, y = _as_arrays(predicted_probs, outcomes)
    if p.size == 0:
        return 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = float(p.size)
    ece = 0.0
    for index in range(bins):
        lo, hi = edges[index], edges[index + 1]
        if index == bins - 1:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        count = int(np.count_nonzero(mask))
        if count == 0:
            continue
        gap = abs(float(np.mean(p[mask])) - float(np.mean(y[mask])))
        ece += (count / total) * gap
    return float(ece)


def reliability_points(
    predicted_probs: Sequence[float],
    outcomes: Sequence[int],
    calibrated_probs: Sequence[float] | None = None,
    bins: int = DEFAULT_BINS,
) -> list[dict[str, Any]]:
    """Per-bin counts and observed rates for the reliability chart."""
    p, y = _as_arrays(predicted_probs, outcomes)
    c = (
        np.asarray(list(calibrated_probs), dtype=float).reshape(-1)
        if calibrated_probs is not None
        else None
    )
    if p.size == 0:
        return []
    edges = np.linspace(0.0, 1.0, bins + 1)
    points: list[dict[str, Any]] = []
    for index in range(bins):
        lo, hi = float(edges[index]), float(edges[index + 1])
        if index == bins - 1:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        count = int(np.count_nonzero(mask))
        if count == 0:
            continue
        points.append(
            {
                "bin_lo": round(lo, 2),
                "bin_hi": round(hi, 2),
                "n": count,
                "mean_predicted": round(float(np.mean(p[mask])), 4),
                "observed_rate": round(float(np.mean(y[mask])), 4),
                "mean_calibrated": (
                    round(float(np.mean(c[mask])), 4) if c is not None else None
                ),
            }
        )
    return points


@dataclass(frozen=True)
class PlattModel:
    status: str
    n: int
    slope_a: float
    intercept_b: float
    brier_raw: float
    brier_recalibrated: float
    ece_raw: float
    ece_calibrated: float
    reliability: list[dict[str, Any]]
    converged: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _negative_log_likelihood(
    a: float, b: float, x: np.ndarray, y: np.ndarray, l2: float
) -> float:
    z = a * x + b
    log_q = -np.logaddexp(0.0, -z)
    log_one_minus_q = -np.logaddexp(0.0, z)
    return float(
        -np.sum(y * log_q + (1.0 - y) * log_one_minus_q) + 0.5 * l2 * (a * a + b * b)
    )


def fit_platt_calibrator(
    predicted_probs: Sequence[float],
    outcomes: Sequence[int],
    *,
    min_samples: int = MIN_SAMPLES,
    l2: float = 1e-2,
    max_iter: int = 200,
    tol: float = 1e-8,
) -> PlattModel:
    """Fit ``p_cal = sigmoid(a * logit(p) + b)`` on verified outcomes."""
    p, y = _as_arrays(predicted_probs, outcomes)
    n = int(p.size)
    if n < min_samples:
        return PlattModel(
            status="insufficient_data",
            n=n,
            slope_a=1.0,
            intercept_b=0.0,
            brier_raw=round(brier_score(p, y), 4),
            brier_recalibrated=round(brier_score(p, y), 4),
            ece_raw=round(expected_calibration_error(p, y), 4),
            ece_calibrated=round(expected_calibration_error(p, y), 4),
            reliability=reliability_points(p, y),
            converged=False,
        )
    if np.unique(y).size < 2:
        # A single observed class cannot identify a slope; keep identity
        # calibration and say so rather than fabricating a fit.
        return PlattModel(
            status="single_class",
            n=n,
            slope_a=1.0,
            intercept_b=0.0,
            brier_raw=round(brier_score(p, y), 4),
            brier_recalibrated=round(brier_score(p, y), 4),
            ece_raw=round(expected_calibration_error(p, y), 4),
            ece_calibrated=round(expected_calibration_error(p, y), 4),
            reliability=reliability_points(p, y),
            converged=False,
        )

    x = _logit(p)
    a, b = 1.0, 0.0
    current = _negative_log_likelihood(a, b, x, y, l2)
    converged = False
    for _ in range(max_iter):
        z = a * x + b
        q = _sigmoid(z)
        residual = q - y
        grad_a = float(np.sum(residual * x) + l2 * a)
        grad_b = float(np.sum(residual) + l2 * b)
        w = q * (1.0 - q)
        h_aa = float(np.sum(w * x * x) + l2)
        h_ab = float(np.sum(w * x))
        h_bb = float(np.sum(w) + l2)
        det = h_aa * h_bb - h_ab * h_ab
        if abs(det) < 1e-12:
            break
        step_a = (h_bb * grad_a - h_ab * grad_b) / det
        step_b = (h_aa * grad_b - h_ab * grad_a) / det
        if max(abs(step_a), abs(step_b)) < tol:
            converged = True
            break

        # Backtracking line search keeps an ill-conditioned step from
        # overshooting into a degenerate (near-separable) solution.
        scale = 1.0
        accepted = False
        for _ in range(40):
            cand_a = float(np.clip(a - scale * step_a, -20.0, 20.0))
            cand_b = float(np.clip(b - scale * step_b, -20.0, 20.0))
            candidate = _negative_log_likelihood(cand_a, cand_b, x, y, l2)
            if candidate < current - 1e-12:
                accepted = True
                break
            scale *= 0.5
        if not accepted:
            break
        gain = current - candidate
        a, b, current = cand_a, cand_b, candidate
        if gain < tol:
            converged = True
            break

    calibrated = _sigmoid(a * x + b)
    return PlattModel(
        status="ok",
        n=n,
        slope_a=round(float(a), 6),
        intercept_b=round(float(b), 6),
        brier_raw=round(brier_score(p, y), 4),
        brier_recalibrated=round(brier_score(calibrated, y), 4),
        ece_raw=round(expected_calibration_error(p, y), 4),
        ece_calibrated=round(expected_calibration_error(calibrated, y), 4),
        reliability=reliability_points(p, y, calibrated),
        converged=converged,
    )


def apply_platt(model: PlattModel, probability: float) -> float:
    """Apply a fitted calibrator to one probability (identity when unfitted)."""
    if model.status != "ok":
        return float(min(1.0, max(0.0, probability)))
    x = float(_logit(np.asarray([probability]))[0])
    return float(_sigmoid(np.asarray([model.slope_a * x + model.intercept_b]))[0])


def population_stability_index(
    baseline: Sequence[float], recent: Sequence[float], bins: int = 5
) -> float:
    """PSI between two predicted-probability distributions (smoothed)."""
    base = np.asarray(list(baseline), dtype=float)
    new = np.asarray(list(recent), dtype=float)
    if base.size == 0 or new.size == 0:
        return 0.0
    edges = np.linspace(0.0, 1.0, bins + 1)
    base_counts, _ = np.histogram(base, bins=edges)
    new_counts, _ = np.histogram(new, bins=edges)
    eps = 1e-6
    base_pct = base_counts / max(base.size, 1)
    new_pct = new_counts / max(new.size, 1)
    base_pct = np.clip(base_pct, eps, None)
    new_pct = np.clip(new_pct, eps, None)
    return float(np.sum((new_pct - base_pct) * np.log(new_pct / base_pct)))


@dataclass(frozen=True)
class DriftStatus:
    status: str
    n: int
    window: int
    psi: float | None
    baseline_brier: float | None
    rolling_brier: float | None
    brier_delta: float | None
    recommended_act_threshold: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _drift_status(
    psi: float | None,
    brier_delta: float | None,
    n: int,
    window: int,
    baseline_brier: float | None,
    rolling_brier: float | None,
) -> DriftStatus:
    if psi is None or brier_delta is None:
        status = "insufficient_data"
    elif psi >= PSI_DRIFT or brier_delta >= BRIER_DRIFT:
        status = "drift_detected"
    elif psi >= PSI_WARNING or brier_delta >= BRIER_WARNING:
        status = "warning"
    else:
        status = "stable"
    return DriftStatus(
        status=status,
        n=n,
        window=window,
        psi=None if psi is None else round(float(psi), 4),
        baseline_brier=None if baseline_brier is None else round(baseline_brier, 4),
        rolling_brier=None if rolling_brier is None else round(rolling_brier, 4),
        brier_delta=None if brier_delta is None else round(brier_delta, 4),
        recommended_act_threshold=(
            TIGHTENED_ACT_THRESHOLD
            if status == "drift_detected"
            else BASE_ACT_THRESHOLD
        ),
    )


def detect_drift(
    events: Iterable[dict[str, Any]],
    *,
    window: int = DEFAULT_WINDOW,
) -> DriftStatus:
    """Compare the last ``window`` events against the preceding window."""
    rows = list(events)
    n = len(rows)
    if window < 1:
        raise ValueError("window must be >= 1")
    if n < window * 2:
        return _drift_status(None, None, n, window, None, None)

    probs = np.asarray([float(row["predicted_p"]) for row in rows], dtype=float)
    outcomes = np.asarray([float(row["success"]) for row in rows], dtype=float)
    errors = (probs - outcomes) ** 2

    baseline_probs, recent_probs = probs[:-window], probs[-window:]
    baseline_errors, recent_errors = errors[:-window], errors[-window:]
    baseline_brier = float(np.mean(baseline_errors))
    rolling_brier = float(np.mean(recent_errors))
    psi = population_stability_index(baseline_probs, recent_probs)
    return _drift_status(
        psi,
        rolling_brier - baseline_brier,
        n,
        window,
        baseline_brier,
        rolling_brier,
    )

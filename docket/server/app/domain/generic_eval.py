"""Domain-agnostic evaluation primitives driven by :class:`DomainPack`.

Reuses TrustChain's deterministic math (D19 confidence, tier-weighted median
agreement, D2 soft-vs-hard routing, policy mask, and regex/citation guards)
for arbitrary agent workflows without requiring loan-specific tables.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.domain.confidence import (
    ALPHA0,
    BETA0,
    MAX_SPREAD,
    ConfidenceResult,
    _band,
    _clamp,
    _route,
    _weighted_median,
    final_confidence,
    normalize_value as legacy_normalize_value,
)
from app.domain.conflicts import PENALTY, Conflict, _is_hard
from app.domain.evidence import IST, parse_ist
from app.domain.mask import MaskResult
from app.domain.packs import DomainPack, get_pack
from app.domain.trace_learning import (
    adaptive_act_threshold,
    get_pack_source_weights,
    match_lessons_for_step,
)


def _active_approval_leases(
    observations: list[dict[str, Any]],
    proposed_action: str,
    now: datetime,
) -> list[dict[str, Any]]:
    """Return unconsumed, unexpired Tier-1 ``approved_action_lease`` observations matching ``proposed_action``.

    A lease matches when its ``action_name`` is the proposed action (or ``*``),
    ``expires_at`` is in the future, and its ``approval_id`` does not appear in
    any ``consumed_approval_lease`` observation.
    """
    consumed: set[str] = set()
    for o in observations:
        if o.get("field") != "consumed_approval_lease":
            continue
        v = o.get("value")
        if isinstance(v, dict) and v.get("approval_id"):
            consumed.add(str(v["approval_id"]))

    active: list[dict[str, Any]] = []
    for o in observations:
        if o.get("field") != "approved_action_lease":
            continue
        if int(o.get("trust_tier", 99)) != 1:
            continue
        v = o.get("value")
        if not isinstance(v, dict):
            continue
        aid = str(v.get("approval_id") or "")
        if not aid or aid in consumed:
            continue
        action = str(v.get("action_name") or "")
        if action not in (proposed_action, "*"):
            continue
        expires_raw = v.get("expires_at")
        if not expires_raw:
            continue
        try:
            expires = datetime.fromisoformat(str(expires_raw).replace("Z", "+00:00"))
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=IST)
        except ValueError:
            continue
        if expires <= now:
            continue
        active.append(o)
    return active


def _lease_allows_observation(
    obs: dict[str, Any], leases: list[dict[str, Any]]
) -> bool:
    """Accept a Tier-1 token observation only if it is a legacy unbound token
    (no approval_id) or its approval_id is covered by an active unconsumed lease."""
    meta = obs.get("meta") if isinstance(obs.get("meta"), dict) else {}
    value = obs.get("value") if isinstance(obs.get("value"), dict) else {}
    aid = meta.get("approval_id") or value.get("approval_id")
    if aid is None:
        return True  # legacy direct Tier-1 token, not bound to any approval
    active_ids = {
        str((_.get("meta") or {}).get("approval_id") or (_.get("value") or {}).get("approval_id"))
        for _ in leases
    }
    return str(aid) in active_ids


@dataclass(frozen=True)
class Observation:
    id: str
    field: str
    value: Any
    source: str
    trust_tier: int
    ts: datetime
    ttl_hours: float | None = None
    is_verified: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class GenericEvaluation:
    pack: DomainPack
    observations: list[Observation]
    conflicts: list[Conflict]
    confidence: ConfidenceResult
    mask: MaskResult
    final_action: str
    allowed: bool
    completeness_score: float
    agreement_score: float
    freshness_score: float
    act_threshold: int = 75
    matched_lessons: list[dict[str, Any]] = field(default_factory=list)
    source_weights: dict[str, float] = field(default_factory=dict)


def coerce_observations(
    raw_items: list[dict[str, Any]],
    pack: DomainPack,
    default_time: datetime,
) -> list[Observation]:
    """Convert raw observation dicts into typed :class:`Observation` items."""
    out: list[Observation] = []
    for idx, raw in enumerate(raw_items, start=1):
        source = str(raw.get("source", "agent_note")).strip()
        explicit_tier = raw.get("trust_tier", raw.get("trustTier"))
        mapped_tier = pack.tier_for(source)
        if explicit_tier is not None:
            tier = int(explicit_tier)
        elif mapped_tier is not None:
            tier = mapped_tier
        else:
            tier = 3
        if not (1 <= tier <= 4):
            raise ValueError(f"trust_tier must be 1..4, got {tier}")

        ts_raw = raw.get("ts")
        ts = parse_ist(ts_raw) if isinstance(ts_raw, str) and ts_raw.strip() else default_time
        ttl_raw = raw.get("ttl_hours", raw.get("ttlHours"))
        ttl_hours = float(ttl_raw) if ttl_raw is not None else None
        out.append(
            Observation(
                id=str(raw.get("id") or f"obs_{idx}"),
                field=str(raw["field"]),
                value=raw.get("value"),
                source=source,
                trust_tier=tier,
                ts=ts,
                ttl_hours=ttl_hours,
                is_verified=bool(raw.get("is_verified", tier <= 2)),
                meta=dict(raw.get("meta") or {}),
            )
        )
    return out


def normalize_for_pack(pack: DomainPack, field_name: str, value: Any) -> float | None:
    """Normalize a value to [0, 1] using pack rules, then legacy D19 rules."""
    if value is None:
        return None
    spec = pack.normalizers.get(field_name)
    if spec:
        kind = spec.get("type")
        if kind == "linear":
            max_val = float(spec.get("max", 100.0)) or 100.0
            return _clamp(float(value) / max_val)
        if kind == "token_map":
            mapping = {str(k).lower(): float(v) for k, v in (spec.get("map") or {}).items()}
            token = str(value).strip().lower()
            if token in mapping:
                return _clamp(mapping[token])
    legacy = legacy_normalize_value(field_name, value)
    if legacy is not None:
        return legacy
    if isinstance(value, str):
        token = value.strip().lower()
        if token in ("true", "yes", "passed", "ok", "success", "granted", "active"):
            return 1.0
        if token in ("false", "no", "failed", "error", "denied", "inactive"):
            return 0.0
    return None


def _canonical_token(pack: DomainPack, obs: Observation) -> str:
    norm = normalize_for_pack(pack, obs.field, obs.value)
    if norm is not None:
        return f"n:{round(norm, 6)}"
    if isinstance(obs.value, bool):
        return f"b:{obs.value}"
    if isinstance(obs.value, (int, float)):
        return f"n:{round(float(obs.value), 6)}"
    return f"s:{str(obs.value).strip().lower()}"


def _make_conflict(
    index: int,
    type_: str,
    flag: str,
    nodes: list[str],
    tier_delta: int,
    highest_tier: int,
) -> Conflict:
    severity = "hard" if _is_hard(flag, tier_delta, highest_tier) else "soft"
    resolution = (
        "blocked_policy_override"
        if flag == "DISTRESS_OVERRIDE"
        else "blocked_numeric_mismatch"
        if flag == "BALANCE_MISMATCH"
        else "flagged_for_human"
    )
    return Conflict(
        id=f"cf_{index}",
        type=type_,
        flag=flag,
        nodes=nodes,
        tier_delta=tier_delta,
        highest_tier=highest_tier,
        severity=severity,
        resolution=resolution,
        penalty=PENALTY.get(flag, 18),
    )


def detect_pack_conflicts(
    observations: list[Observation],
    pack: DomainPack,
    context_time: datetime | None = None,
) -> list[Conflict]:
    """Run generic cross-source, settlement-lag, numeric-delta, and override-keyword checks."""
    found: list[tuple[str, str, list[str], int, int]] = []
    now = context_time or datetime.now(IST)

    # 1. Semantic groups declared on the pack + every individual field with >=2 sources.
    groups: list[tuple[str, ...]] = list(pack.conflict_groups)
    grouped_fields = {f for grp in groups for f in grp}
    single_fields = sorted(
        {obs.field for obs in observations if obs.field not in grouped_fields}
    )
    for field_name in single_fields:
        groups.append((field_name,))

    for fields in groups:
        items = [obs for obs in observations if obs.field in fields and obs.value is not None]
        if len({obs.source for obs in items}) < 2:
            continue
        tokens = {_canonical_token(pack, obs) for obs in items}
        if len(tokens) < 2:
            continue
        tiers = [obs.trust_tier for obs in items]
        tier_delta = max(tiers) - min(tiers)
        highest = max(tiers)
        type_ = (
            "source_vs_source_peer"
            if tier_delta == 0
            else "authority_vs_unverified"
            if highest >= 4 and min(tiers) <= 1
            else "source_vs_note"
        )
        found.append(
            (type_, "CONFLICTING", sorted(obs.id for obs in items), tier_delta, highest)
        )

    # 1b. Pending settlement lag (Tier 3/4 paid claim <= 4h after Tier 1/2 non-paid status).
    paid_claims = [
        obs for obs in observations
        if obs.field == "payment_claim"
        and obs.trust_tier >= 3
        and str(obs.value).strip().lower() in ("paid", "true", "yes")
    ]
    unpaid_statuses = [
        obs for obs in observations
        if obs.field == "payment_status"
        and obs.trust_tier <= 2
        and str(obs.value).strip().lower() != "paid"
    ]
    if paid_claims and unpaid_statuses:
        claim_obs = max(paid_claims, key=lambda o: o.ts)
        stat_obs = max(unpaid_statuses, key=lambda o: o.ts)
        if timedelta(0) <= (claim_obs.ts - stat_obs.ts) <= timedelta(hours=4) and (now - claim_obs.ts) <= timedelta(hours=4):
            found.append(
                (
                    "settlement_lag",
                    "PENDING_SETTLEMENT",
                    sorted([claim_obs.id, stat_obs.id]),
                    abs(claim_obs.trust_tier - stat_obs.trust_tier),
                    max(claim_obs.trust_tier, stat_obs.trust_tier),
                )
            )

    # 2. Numeric delta tolerance rules.
    for delta_rule in pack.numeric_delta_rules:
        items = [
            obs
            for obs in observations
            if obs.field in delta_rule.fields and isinstance(obs.value, (int, float))
        ]
        if len({obs.field for obs in items}) < 2:
            continue
        vals = [float(obs.value) for obs in items]
        high, low = max(vals), min(vals)
        diff = high - low
        if diff == 0:
            continue
        diff_pct = (diff / max(abs(high), 1.0)) * 100.0
        minor = diff < delta_rule.minor_abs and diff_pct < delta_rule.minor_pct
        flag = "MINOR_DRIFT" if minor else "BALANCE_MISMATCH"
        high_obs = next(obs for obs in items if float(obs.value) == high)
        low_obs = next(obs for obs in items if float(obs.value) == low)
        tiers = [high_obs.trust_tier, low_obs.trust_tier]
        found.append(
            (
                delta_rule.name,
                flag,
                sorted({high_obs.id, low_obs.id}),
                max(tiers) - min(tiers),
                max(tiers),
            )
        )

    # 3. Override / critical safety signals.
    if pack.override_keywords:
        for obs in observations:
            if obs.value is None:
                continue
            text = str(obs.value).lower()
            if any(kw in text for kw in pack.override_keywords):
                found.append(
                    ("policy_override", "DISTRESS_OVERRIDE", [obs.id], 0, obs.trust_tier)
                )
                break

    return [
        _make_conflict(idx, t, fl, nodes, td, ht)
        for idx, (t, fl, nodes, td, ht) in enumerate(found, start=1)
    ]


def _pack_posterior(
    conn: sqlite3.Connection | None, pack_id: str, action: str
) -> int:
    if conn is None:
        return round(100 * ALPHA0 / (ALPHA0 + BETA0))
    row = conn.execute(
        "SELECT alpha, beta FROM calibration_buckets WHERE persona = ? AND action = ?",
        (pack_id, action),
    ).fetchone()
    if row is None:
        return round(100 * ALPHA0 / (ALPHA0 + BETA0))
    alpha, beta = float(row["alpha"]), float(row["beta"])
    denom = alpha + beta
    return 50 if denom <= 0 else round(100 * alpha / denom)


def apply_pack_mask(
    pack: DomainPack,
    proposed_action: str,
    observations: list[Observation],
    conflicts: list[Conflict],
    context_time: datetime | None = None,
    approval_leases: list[dict[str, Any]] | None = None,
) -> MaskResult:
    """Evaluate declarative ``pack.mask_rules`` against current observations."""
    triggered: list[str] = []
    blocked = False
    final_action = proposed_action
    now = context_time or datetime.now(IST)

    def hit(rule_id: str, fallback: str) -> None:
        nonlocal blocked, final_action
        triggered.append(rule_id)
        if not blocked:
            blocked = True
            final_action = fallback

    def _has_consent(consent_field: str | None) -> bool:
        if not consent_field:
            return False
        return any(
            obs.field == consent_field
            and obs.trust_tier <= 2
            and str(obs.value).strip().lower() in ("true", "1", "yes", "granted")
            for obs in observations
        )

    has_override = any(c.flag == "DISTRESS_OVERRIDE" for c in conflicts)
    has_active_lease = any(
        str((lease.get("value") or {}).get("action_name") or "") in (proposed_action, "*")
        for lease in (approval_leases or [])
    )

    for rule in pack.mask_rules:
        if "*" not in rule.actions and proposed_action not in rule.actions:
            continue
        if rule.block_if_override_signal and has_override:
            hit(rule.rule_id, rule.fallback_action)
        if rule.time_window_ist is not None:
            start_h = int(rule.time_window_ist.get("start_hour", 8))
            end_h = int(rule.time_window_ist.get("end_hour", 19))
            consent_f = rule.time_window_ist.get("consent_field")
            ist_hour = now.astimezone(IST).hour
            if (ist_hour < start_h or ist_hour >= end_h) and not _has_consent(consent_f):
                hit(rule.rule_id, rule.fallback_action)
        if rule.block_if_field_true is not None:
            fld = str(rule.block_if_field_true.get("field", ""))
            consent_f = rule.block_if_field_true.get("consent_field")
            is_true = any(
                obs.field == fld and str(obs.value).strip().lower() in ("true", "1", "yes")
                for obs in observations
            )
            if is_true and not _has_consent(consent_f):
                hit(rule.rule_id, rule.fallback_action)
        if rule.block_if_field_equals is not None:
            fld = str(rule.block_if_field_equals.get("field", ""))
            bad_val = str(rule.block_if_field_equals.get("value", "")).strip().lower()
            if any(obs.field == fld and str(obs.value).strip().lower() == bad_val for obs in observations):
                hit(rule.rule_id, rule.fallback_action)
        if rule.max_contacts_7d is not None:
            cutoff = now - timedelta(days=7)
            recent_contacts = sum(
                1 for obs in observations if obs.field == "contact_event" and obs.ts >= cutoff
            )
            if recent_contacts >= rule.max_contacts_7d:
                hit(rule.rule_id, rule.fallback_action)
        if rule.require_min_tier is not None:
            if not any(obs.trust_tier <= rule.require_min_tier for obs in observations):
                if not has_active_lease:
                    hit(rule.rule_id, rule.fallback_action)
        if rule.require_field_equals is not None:
            req_field = str(rule.require_field_equals["field"])
            req_val = str(rule.require_field_equals["value"]).strip().lower()
            min_tier = int(rule.require_field_equals.get("min_tier", 4))
            ok = any(
                obs.field == req_field
                and obs.trust_tier <= min_tier
                and str(obs.value).strip().lower() == req_val
                for obs in observations
            )
            if not ok and not has_active_lease:
                hit(rule.rule_id, rule.fallback_action)
        if rule.require_tier1_token is not None:
            tok = rule.require_tier1_token
            leases = [x for x in (approval_leases or [])]
            ok = any(
                obs.field == tok
                and obs.trust_tier == 1
                and bool(obs.value)
                and _lease_allows_observation(
                    {"meta": obs.meta, "value": obs.value}, leases
                )
                for obs in observations
            )
            if not ok:
                hit(rule.rule_id, rule.fallback_action)

    return MaskResult(
        blocked=blocked,
        final_action=final_action,
        scheduled_for=None,
        rule_ids=triggered,
    )


def evaluate_observations(
    pack_id: str,
    proposed_action: str,
    raw_observations: list[dict[str, Any]],
    context_time: datetime | None = None,
    conn: sqlite3.Connection | None = None,
    *,
    source_weights: dict[str, float] | None = None,
    learning_enabled: bool = True,
    pack_override: DomainPack | None = None,
    act_threshold_override: int | None = None,
) -> GenericEvaluation:
    """Run conflict, confidence, and policy-mask evaluation for any DomainPack.

    ``pack_override`` evaluates against a candidate pack without registering it
    (counterfactual policy simulation). ``act_threshold_override`` simulates a
    stricter/looser confidence gate in ``[50, 98]``.
    """
    pack = pack_override if pack_override is not None else get_pack(pack_id)
    now = context_time or datetime.now(IST)
    observations = coerce_observations(raw_observations, pack, now)
    conflicts = detect_pack_conflicts(observations, pack, context_time=now)
    approval_leases = _active_approval_leases(
        [
            {"field": o.field, "trust_tier": o.trust_tier, "value": o.value, "meta": o.meta}
            for o in observations
        ],
        proposed_action,
        now,
    )
    mask = apply_pack_mask(
        pack,
        proposed_action,
        observations,
        conflicts,
        context_time=now,
        approval_leases=approval_leases,
    )

    active_weights: dict[str, float] = {}
    if learning_enabled:
        active_weights = (
            dict(source_weights)
            if source_weights is not None
            else get_pack_source_weights(conn, pack.pack_id)
        )

    # Completeness
    if pack.required_fields:
        missing = [
            f
            for f in pack.required_fields
            if not any(obs.field == f and obs.value is not None for obs in observations)
        ]
        comp = (len(pack.required_fields) - len(missing)) / len(pack.required_fields)
    else:
        missing = []
        comp = 1.0 if observations else 0.0

    # Tier-weighted agreement (modulated by learned source reliability)
    by_field: dict[str, list[tuple[float, float]]] = {}
    signals_by_field: dict[str, list[float]] = {}
    for obs in observations:
        norm = normalize_for_pack(pack, obs.field, obs.value)
        if norm is None:
            continue
        mult = active_weights.get(obs.source, 1.0)
        raw_weight = 1.0 / obs.trust_tier
        weight = raw_weight * mult
        by_field.setdefault(obs.field, []).append((norm, weight))
        # Unweighted by learned mult so Trace Learning can never suppress a Tier-1 strong_signal.
        signals_by_field.setdefault(obs.field, []).append(norm * raw_weight)

    agr_scores: list[float] = []
    for pairs in by_field.values():
        if len(pairs) < 2:
            continue
        median = _weighted_median(pairs)
        total_w = sum(w for _, w in pairs)
        spread = sum(w * abs(v - median) for v, w in pairs) / total_w
        agr_scores.append(_clamp(1.0 - spread / MAX_SPREAD))
    agr = sum(agr_scores) / len(agr_scores) if agr_scores else 1.0

    # Freshness
    if observations:
        fresh_list = []
        for obs in observations:
            ttl = obs.ttl_hours if obs.ttl_hours is not None else pack.ttl_for(obs.field)
            age_h = max(0.0, (now - obs.ts).total_seconds() / 3600.0)
            fresh_list.append(_clamp(1.0 - age_h / max(ttl, 1e-6)))
        fresh = sum(fresh_list) / len(fresh_list)
    else:
        fresh = 0.0

    penalty = sum(c.penalty for c in conflicts)
    strong_signal = any(
        len(sigs) >= 2 and max(sigs) >= 0.85 and min(sigs) <= 0.15
        for sigs in signals_by_field.values()
    )
    if strong_signal:
        penalty += 20

    prior = max(0, min(100, round(100 * (0.35 * comp + 0.40 * agr + 0.25 * fresh) - penalty)))
    posterior = _pack_posterior(conn if learning_enabled else None, pack.pack_id, mask.final_action)
    final = final_confidence(prior, posterior)
    route = _route(final, conflicts, strong_signal)
    if mask.blocked and route == "act":
        route = "verify_and_nudge" if final >= 50 else "escalate_human"

    matched_lessons: list[dict[str, Any]] = []
    act_floor = 75
    if learning_enabled:
        matched_lessons, caution_delta = match_lessons_for_step(
            conn,
            pack_id=pack.pack_id,
            action_name=proposed_action,
            sources=[obs.source for obs in observations],
        )
        act_floor = adaptive_act_threshold(
            conn,
            pack_id=pack.pack_id,
            action_name=proposed_action,
            caution_delta=caution_delta,
        )
    if act_threshold_override is not None:
        act_floor = max(50, min(98, int(act_threshold_override)))
    # Monotonic tightening only: never downgrade escalate_human or relax a block.
    if route == "act" and final < act_floor:
        route = "verify_and_nudge"

    final_action = (
        "no_action"
        if route == "escalate_human" and mask.final_action == "no_action"
        else "human_review"
        if route == "escalate_human"
        else mask.final_action
    )
    conf = ConfidenceResult(
        prior=prior,
        posterior=posterior,
        final=final,
        band=_band(final),
        missing_fields=missing,
        route=route,
        disagreement_penalty=penalty,
        strong_signal=strong_signal,
    )
    return GenericEvaluation(
        pack=pack,
        observations=observations,
        conflicts=conflicts,
        confidence=conf,
        mask=mask,
        final_action=final_action,
        allowed=not mask.blocked and route != "escalate_human",
        completeness_score=round(comp, 4),
        agreement_score=round(agr, 4),
        freshness_score=round(fresh, 4),
        act_threshold=act_floor,
        matched_lessons=matched_lessons,
        source_weights=active_weights,
    )


def check_pack_citation_guards(
    pack: DomainPack,
    text: str,
    cited_rule_ids: list[str],
    retrieved_rule_ids: list[str],
    observations: list[Observation],
    *,
    require_citations: bool = False,
    approval_leases: list[dict[str, Any]] | None = None,
) -> tuple[bool, str, list[str]]:
    """Run subset citation check + pack regex guards."""
    if require_citations and not cited_rule_ids:
        return False, "REFUSED: MISSING_CITATIONS", []
    if cited_rule_ids:
        allowed_set = set(retrieved_rule_ids)
        if any(rid not in allowed_set for rid in cited_rule_ids):
            return False, "REFUSED: UNGROUNDED_RULE_ID", []

    leases = [x for x in (approval_leases or [])]
    for guard in pack.citation_guards:
        if guard.override_tier1_field and any(
            obs.field == guard.override_tier1_field
            and obs.trust_tier == 1
            and bool(obs.value)
            and _lease_allows_observation(
                {"meta": obs.meta, "value": obs.value}, leases
            )
            for obs in observations
        ):
            continue
        if re.search(guard.pattern, text, re.IGNORECASE):
            return False, guard.refusal_code, [guard.rule_id]

    return True, "passed", []

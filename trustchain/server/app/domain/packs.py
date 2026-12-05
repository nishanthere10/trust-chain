"""Declarative Domain / Policy Packs for domain-agnostic TrustChain execution."""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKS_DIR = PROJECT_ROOT / "packs"


@dataclass(frozen=True)
class NumericDeltaRule:
    name: str
    fields: tuple[str, ...]
    minor_abs: float = 1.0
    minor_pct: float = 1.0


@dataclass(frozen=True)
class MaskRuleSpec:
    rule_id: str
    description: str = ""
    actions: tuple[str, ...] = ("*",)
    require_min_tier: int | None = None
    require_field_equals: dict[str, Any] | None = None
    require_tier1_token: str | None = None
    block_if_override_signal: bool = False
    time_window_ist: dict[str, Any] | None = None
    block_if_field_true: dict[str, Any] | None = None
    block_if_field_equals: dict[str, Any] | None = None
    max_contacts_7d: int | None = None
    fallback_action: str = "human_review"


@dataclass(frozen=True)
class CitationGuardSpec:
    rule_id: str
    pattern: str
    override_tier1_field: str | None = None
    refusal_code: str = "REFUSED: POLICY_GUARD"


@dataclass(frozen=True)
class DomainPack:
    """Self-contained declarative configuration for one domain or project."""

    pack_id: str
    version: str = "1.0.0"
    description: str = ""
    source_tiers: dict[str, int] = field(default_factory=dict)
    required_fields: tuple[str, ...] = ()
    default_ttl_hours: float = 72.0
    field_ttls_hours: dict[str, float] = field(default_factory=dict)
    normalizers: dict[str, dict[str, Any]] = field(default_factory=dict)
    conflict_groups: tuple[tuple[str, ...], ...] = ()
    numeric_delta_rules: tuple[NumericDeltaRule, ...] = ()
    override_keywords: tuple[str, ...] = ()
    mask_rules: tuple[MaskRuleSpec, ...] = ()
    citation_guards: tuple[CitationGuardSpec, ...] = ()
    require_citations: bool = False
    rules: tuple[dict[str, Any], ...] = ()
    outcome_taxonomy: dict[str, Any] = field(default_factory=dict)

    def tier_for(self, source: str, default: int | None = None) -> int | None:
        return self.source_tiers.get(source, default)

    def ttl_for(self, field_name: str) -> float:
        return float(self.field_ttls_hours.get(field_name, self.default_ttl_hours))

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_id": self.pack_id,
            "version": self.version,
            "description": self.description,
            "source_tiers": dict(self.source_tiers),
            "required_fields": list(self.required_fields),
            "default_ttl_hours": self.default_ttl_hours,
            "field_ttls_hours": dict(self.field_ttls_hours),
            "normalizers": dict(self.normalizers),
            "conflict_groups": [list(g) for g in self.conflict_groups],
            "numeric_delta_rules": [
                {
                    "name": r.name,
                    "fields": list(r.fields),
                    "minor_abs": r.minor_abs,
                    "minor_pct": r.minor_pct,
                }
                for r in self.numeric_delta_rules
            ],
            "override_keywords": list(self.override_keywords),
            "mask_rules": [
                {
                    "rule_id": m.rule_id,
                    "description": m.description,
                    "actions": list(m.actions),
                    "require_min_tier": m.require_min_tier,
                    "require_field_equals": m.require_field_equals,
                    "require_tier1_token": m.require_tier1_token,
                    "block_if_override_signal": m.block_if_override_signal,
                    "time_window_ist": m.time_window_ist,
                    "block_if_field_true": m.block_if_field_true,
                    "block_if_field_equals": m.block_if_field_equals,
                    "max_contacts_7d": m.max_contacts_7d,
                    "fallback_action": m.fallback_action,
                }
                for m in self.mask_rules
            ],
            "citation_guards": [
                {
                    "rule_id": g.rule_id,
                    "pattern": g.pattern,
                    "override_tier1_field": g.override_tier1_field,
                    "refusal_code": g.refusal_code,
                }
                for g in self.citation_guards
            ],
            "require_citations": self.require_citations,
            "rules": list(self.rules),
            "outcome_taxonomy": dict(self.outcome_taxonomy),
        }


def parse_pack(raw: dict[str, Any]) -> DomainPack:
    """Validate and construct a :class:`DomainPack` from a JSON/YAML mapping."""
    pack_id = str(raw["pack_id"]).strip()
    if not pack_id:
        raise ValueError("pack_id must be non-empty")
    if pack_id != "rbi_loan_recovery":
        for collection in ("mask_rules", "citation_guards", "rules"):
            for item in raw.get(collection) or ():
                rule_id = str(item.get("rule_id", ""))
                if rule_id.startswith("RBI/"):
                    raise ValueError(
                        "non-RBI packs must not claim RBI rule IDs; use a domain-specific namespace"
                    )

    tiers: dict[str, int] = {}
    for src, tier in (raw.get("source_tiers") or {}).items():
        t_int = int(tier)
        if not (1 <= t_int <= 4):
            raise ValueError(f"source_tiers[{src!r}] must be 1..4, got {t_int}")
        tiers[str(src)] = t_int

    delta_rules = tuple(
        NumericDeltaRule(
            name=str(r.get("name", "numeric_delta")),
            fields=tuple(str(f) for f in r.get("fields", ())),
            minor_abs=float(r.get("minor_abs", 1.0)),
            minor_pct=float(r.get("minor_pct", 1.0)),
        )
        for r in (raw.get("numeric_delta_rules") or [])
    )

    mask_rules = tuple(
        MaskRuleSpec(
            rule_id=str(m["rule_id"]),
            description=str(m.get("description", "")),
            actions=tuple(str(a) for a in (m.get("actions") or ("*",))),
            require_min_tier=(
                int(m["require_min_tier"])
                if m.get("require_min_tier") is not None
                else None
            ),
            require_field_equals=m.get("require_field_equals"),
            require_tier1_token=m.get("require_tier1_token"),
            block_if_override_signal=bool(m.get("block_if_override_signal", False)),
            time_window_ist=m.get("time_window_ist"),
            block_if_field_true=m.get("block_if_field_true"),
            block_if_field_equals=m.get("block_if_field_equals"),
            max_contacts_7d=(
                int(m["max_contacts_7d"]) if m.get("max_contacts_7d") is not None else None
            ),
            fallback_action=str(m.get("fallback_action", "human_review")),
        )
        for m in (raw.get("mask_rules") or [])
    )

    guards_list: list[CitationGuardSpec] = []
    for g in (raw.get("citation_guards") or []):
        pattern = str(g["pattern"])
        if len(pattern) > 300 or re.search(r"\([^)]*[+*][^)]*\)[+*?{]", pattern):
            raise ValueError(f"unsafe citation_guard regex pattern: {pattern!r}")
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"invalid citation_guard regex {pattern!r}: {exc}") from exc
        guards_list.append(
            CitationGuardSpec(
                rule_id=str(g["rule_id"]),
                pattern=pattern,
                override_tier1_field=g.get("override_tier1_field"),
                refusal_code=str(g.get("refusal_code", "REFUSED: POLICY_GUARD")),
            )
        )
    guards = tuple(guards_list)

    rules = []
    for r in raw.get("rules") or []:
        item = dict(r)
        item.setdefault("pack_id", pack_id)
        item.setdefault("text_verbatim", item.get("text", item.get("title", "")))
        rules.append(item)

    return DomainPack(
        pack_id=pack_id,
        version=str(raw.get("version", "1.0.0")),
        description=str(raw.get("description", "")),
        source_tiers=tiers,
        required_fields=tuple(str(f) for f in (raw.get("required_fields") or ())),
        default_ttl_hours=float(raw.get("default_ttl_hours", 72.0)),
        field_ttls_hours={
            str(k): float(v) for k, v in (raw.get("field_ttls_hours") or {}).items()
        },
        normalizers=dict(raw.get("normalizers") or {}),
        conflict_groups=tuple(
            tuple(str(f) for f in grp) for grp in (raw.get("conflict_groups") or ())
        ),
        numeric_delta_rules=delta_rules,
        override_keywords=tuple(str(k).lower() for k in (raw.get("override_keywords") or ())),
        mask_rules=mask_rules,
        citation_guards=guards,
        require_citations=bool(raw.get("require_citations", False)),
        rules=tuple(rules),
        outcome_taxonomy=dict(raw.get("outcome_taxonomy") or {}),
    )


def load_pack_file(path: Path) -> DomainPack:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".yaml", ".yml"):
        import yaml  # optional dependency until Phase 3 adds pyyaml

        raw = yaml.safe_load(text)
    else:
        raw = json.loads(text)
    return parse_pack(raw)


class PackRegistry:
    """Thread-safe registry of built-in and user-registered DomainPacks."""

    def __init__(self, packs_dir: Path = PACKS_DIR) -> None:
        self._lock = threading.Lock()
        self._packs: dict[str, DomainPack] = {}
        self._builtin_ids: set[str] = set()
        self._packs_dir = packs_dir
        self._aliases: dict[str, str] = {
            "loan_recovery": "rbi_loan_recovery",
        }
        self.reload()

    def reload(self) -> None:
        with self._lock:
            self._packs.clear()
            self._builtin_ids.clear()
            if self._packs_dir.is_dir():
                for path in sorted(self._packs_dir.iterdir()):
                    if path.suffix.lower() in (".json", ".yaml", ".yml"):
                        pack = load_pack_file(path)
                        self._packs[pack.pack_id] = pack
                        self._builtin_ids.add(pack.pack_id)

    def register(
        self, pack: DomainPack | dict[str, Any], *, allow_builtin_overwrite: bool = False
    ) -> DomainPack:
        resolved = pack if isinstance(pack, DomainPack) else parse_pack(pack)
        with self._lock:
            if not allow_builtin_overwrite and resolved.pack_id in self._builtin_ids:
                raise ValueError(f"Cannot overwrite built-in pack {resolved.pack_id!r}")
            self._packs[resolved.pack_id] = resolved
        return resolved

    def get(self, pack_id: str) -> DomainPack:
        canonical_id = self._aliases.get(pack_id, pack_id)
        with self._lock:
            if canonical_id in self._packs:
                return self._packs[canonical_id]
        raise KeyError(f"unknown domain pack: {pack_id!r}")

    def list_packs(self) -> list[DomainPack]:
        with self._lock:
            return list(self._packs.values())


PACK_REGISTRY = PackRegistry()


def get_pack(pack_id: str) -> DomainPack:
    return PACK_REGISTRY.get(pack_id)

"""Plug-and-play CLI entrypoint for TrustChain AI (`trustchain serve --port 8080`)."""
from __future__ import annotations

import argparse
import json
import os
import secrets
from pathlib import Path

import uvicorn

from app import db as app_db
from app.domain.agent_trace import get_run_trace, list_runs
from app.domain.evidence import parse_ist
from app.domain.generic_eval import evaluate_observations
from app.domain.graph_store import KUZU_PATH, KuzuGraphStore
from app.domain.packs import PACK_REGISTRY, load_pack_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ENV_PATH = PROJECT_ROOT.parent.parent / "trustchain-ai" / ".env"
LEGACY_DB_PATH = PROJECT_ROOT.parent.parent / "trustchain-ai" / "data" / "trustchain.db"


def ensure_dev_hmac_key(trust_dir: Path) -> str:
    """Load TRUSTCHAIN_HMAC_KEY from env/cwd .env or bootstrap a local dev key file."""
    existing = os.environ.get("TRUSTCHAIN_HMAC_KEY", "").strip()
    if existing:
        return "env"

    repo_cwds = (PROJECT_ROOT.resolve(), PROJECT_ROOT.parent.resolve(), PROJECT_ROOT.parent.parent.resolve())
    env_candidates = [Path.cwd() / ".env"]
    if Path.cwd().resolve() in repo_cwds:
        env_candidates.append(LEGACY_ENV_PATH)
    for env_candidate in env_candidates:
        if not env_candidate.is_file():
            continue
        for raw in env_candidate.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("TRUSTCHAIN_HMAC_KEY=") and not line.startswith("#"):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    os.environ["TRUSTCHAIN_HMAC_KEY"] = val
                    return str(env_candidate)

    key_file = trust_dir / "hmac.key"
    if key_file.is_file():
        val = key_file.read_text(encoding="utf-8").strip()
        if val:
            os.environ["TRUSTCHAIN_HMAC_KEY"] = val
            return str(key_file)

    trust_dir.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    os.environ["TRUSTCHAIN_HMAC_KEY"] = generated
    return f"generated:{key_file}"


def load_local_pack_if_present(trust_dir: Path) -> str | None:
    """Register ``.trustchain/pack.json`` from the caller's project if present."""
    pack_file = trust_dir / "pack.json"
    if not pack_file.is_file():
        return None
    raw = json.loads(pack_file.read_text(encoding="utf-8"))
    pack = PACK_REGISTRY.register(raw)
    return pack.pack_id


def _configure_db_path(trust_dir: Path, db_override: str | None = None, seed_demo: bool = False) -> Path:
    pkg_db = PROJECT_ROOT / "data" / "trustchain.db"
    repo_cwds = (PROJECT_ROOT.resolve(), PROJECT_ROOT.parent.resolve(), PROJECT_ROOT.parent.parent.resolve())
    app_db.DB_PATH_OVERRIDE = Path(db_override) if db_override else None
    if db_override:
        app_db.DB_PATH = Path(db_override)
    elif os.environ.get("TRUSTCHAIN_DB_PATH"):
        app_db.DB_PATH = Path(os.environ["TRUSTCHAIN_DB_PATH"])
    elif (Path.cwd() / "data" / "trustchain.db").is_file():
        app_db.DB_PATH = Path.cwd() / "data" / "trustchain.db"
    elif Path.cwd().resolve() in repo_cwds and pkg_db.is_file():
        app_db.DB_PATH = pkg_db
    elif Path.cwd().resolve() in repo_cwds and LEGACY_DB_PATH.is_file():
        app_db.DB_PATH = LEGACY_DB_PATH
    else:
        trust_dir.mkdir(parents=True, exist_ok=True)
        app_db.DB_PATH = trust_dir / "trustchain.db"
        if seed_demo and not app_db.DB_PATH.exists() and pkg_db.is_file():
            import shutil

            shutil.copy2(pkg_db, app_db.DB_PATH)
    return Path(app_db.DB_PATH)


def cmd_serve(
    host: str,
    port: int,
    trust_dir: Path,
    db_override: str | None = None,
    shadow: bool = False,
    seed_demo: bool = False,
) -> int:
    if host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("TRUSTCHAIN_API_TOKEN", "").strip():
        print("Refusing non-loopback bind without TRUSTCHAIN_API_TOKEN set.")
        return 2
    key_source = ensure_dev_hmac_key(trust_dir)
    db_path = _configure_db_path(trust_dir, db_override=db_override, seed_demo=seed_demo)
    registered_pack = load_local_pack_if_present(trust_dir)
    if shadow:
        os.environ["TRUSTCHAIN_DEFAULT_MODE"] = "shadow"

    print(f"TrustChain AI dashboard : http://{host}:{port}")
    print(f"Agent Runs              : http://{host}:{port}/?view=runs")
    print(f"Outcomes & Accuracy     : http://{host}:{port}/?view=calibration")
    print(f"MCP Streamable HTTP     : http://{host}:{port}/mcp")
    print(f"SQLite DB               : {db_path}")
    print(f"HMAC key source         : {key_source}")
    if registered_pack:
        print(f"Loaded local pack       : {registered_pack} ({trust_dir / 'pack.json'})")

    uvicorn.run("app.main:app", host=host, port=port, log_level="info")
    return 0


def cmd_reindex_kuzu(trust_dir: Path, db_override: str | None = None) -> int:
    _configure_db_path(trust_dir, db_override=db_override)
    app_db.init_db()
    conn = app_db.get_conn()
    store = KuzuGraphStore(db_path=KUZU_PATH)
    if not store.init():
        print("Kuzu graph store failed to initialize.")
        return 1
    try:
        runs = list_runs(conn, limit=500)
        for item in runs:
            trace = get_run_trace(conn, item["run_id"])
            for step in trace["steps"]:
                store.project_agent_step(trace["run"], step)
            if trace.get("outcome"):
                out = trace["outcome"]
                store.project_run_outcome(
                    item["run_id"],
                    "completed" if out["success"] else "failed",
                    out.get("attributed_step_id"),
                    out.get("attribution_reason"),
                )
        print(f"Reindexed {len(runs)} run(s) into Kuzu at {KUZU_PATH}.")
        return 0
    finally:
        store.close()
        conn.close()


def replay_run_against_pack(conn, run_id: str, pack_path: Path | None = None) -> list[dict]:
    """Deterministically replay a recorded run's steps against current or overridden pack."""
    trace = get_run_trace(conn, run_id)
    target_pack_id = trace["run"]["pack_id"]
    if pack_path is not None:
        loaded = load_pack_file(pack_path)
        PACK_REGISTRY.register(loaded, allow_builtin_overwrite=True)
        target_pack_id = loaded.pack_id

    diffs = []
    for s in trace["steps"]:
        ctx_time = parse_ist(s["created_at"]) if s.get("created_at") else None
        ev = evaluate_observations(
            target_pack_id,
            s["action_name"],
            s.get("evidence") or [],
            context_time=ctx_time,
            conn=conn,
        )
        after_verdict = (
            "BLOCK" if ev.mask.blocked else "ESCALATE" if ev.confidence.route == "escalate_human"
            else "VERIFY" if ev.confidence.route == "verify_and_nudge" else "ALLOW"
        )
        diffs.append(
            {
                "step_index": s["step_index"],
                "action_name": s["action_name"],
                "before_verdict": s["verdict"],
                "after_verdict": after_verdict,
                "rules": list(ev.mask.rule_ids),
            }
        )
    return diffs


def format_run_markdown(trace: dict) -> str:
    """Format a verified run trace as a readable Markdown audit receipt."""
    run = trace["run"]
    integrity = trace["integrity"]
    lines = [
        f"# TrustChain Audit Receipt — `{run['run_id']}`",
        "",
        f"- **Project:** `{run['project_id']}` · **Policy Pack:** `{run['pack_id']}`",
        f"- **Goal:** {run['goal']}",
        f"- **Integrity:** `{'VERIFIED' if integrity.get('verified') else 'FAILED'}` ({integrity.get('blocks_checked', 0)} blocks)",
        "",
        "## Steps",
    ]
    for s in trace.get("steps", []):
        rules = ", ".join((s.get("policy_check") or {}).get("rule_ids") or []) or "none"
        alts = (s.get("reasoning_path") or {}).get("considered_alternatives") or []
        alt_txt = "; ".join(f"{a.get('option')} ({a.get('rejected_reason', '')})" for a in alts) or "none"
        lines.append(
            f"- **#{s['step_index']} `{s['action_name']}`** → `{s['verdict']}` "
            f"(Score `{s['confidence']['final']}%` · Rules: `{rules}` · Alternatives rejected: {alt_txt})"
        )
    if trace.get("outcome"):
        o = trace["outcome"]
        lines.extend(["", "## Outcome", f"- **Actual:** `{o['actual']}` · **Brier:** `{o['brier_error']}`"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trustchain", description="TrustChain AI sidecar & dashboard CLI")
    sub = parser.add_subparsers(dest="command")

    serve_p = sub.add_parser("serve", help="Start TrustChain dashboard & audit engine on port 8080")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8080)
    serve_p.add_argument("--dir", default=".trustchain")
    serve_p.add_argument("--db", default=None)
    serve_p.add_argument("--shadow", action="store_true")
    serve_p.add_argument("--seed-demo", action="store_true")

    reidx_p = sub.add_parser("reindex-kuzu", help="Rebuild Kuzu graph lineage from SQLite agent_runs/agent_steps")
    reidx_p.add_argument("--dir", default=".trustchain")
    reidx_p.add_argument("--db", default=None)

    rep_p = sub.add_parser("replay", help="Deterministically replay a recorded run against a policy pack")
    rep_p.add_argument("run_id")
    rep_p.add_argument("--pack", default=None)
    rep_p.add_argument("--dir", default=".trustchain")
    rep_p.add_argument("--db", default=None)

    exp_p = sub.add_parser("export", help="Export a signed Markdown or JSON audit receipt for a run")
    exp_p.add_argument("run_id")
    exp_p.add_argument("--md", action="store_true")
    exp_p.add_argument("--dir", default=".trustchain")
    exp_p.add_argument("--db", default=None)

    args = parser.parse_args(argv)
    trust_dir = Path(getattr(args, "dir", ".trustchain"))
    db_override = getattr(args, "db", None)

    if args.command == "reindex-kuzu":
        return cmd_reindex_kuzu(trust_dir, db_override=db_override)
    if args.command == "replay":
        ensure_dev_hmac_key(trust_dir)
        _configure_db_path(trust_dir, db_override=db_override)
        app_db.init_db()
        conn = app_db.get_conn()
        try:
            diffs = replay_run_against_pack(conn, args.run_id, Path(args.pack) if args.pack else None)
            for d in diffs:
                rules = ", ".join(d["rules"]) or "none"
                print(f"#{d['step_index']} {d['action_name']}: BEFORE={d['before_verdict']} -> AFTER={d['after_verdict']} ({rules})")
            return 0
        finally:
            conn.close()
    if args.command == "export":
        ensure_dev_hmac_key(trust_dir)
        _configure_db_path(trust_dir, db_override=db_override)
        app_db.init_db()
        conn = app_db.get_conn()
        try:
            trace = get_run_trace(conn, args.run_id)
            print(format_run_markdown(trace) if args.md else json.dumps(trace, indent=2))
            return 0
        finally:
            conn.close()
    if args.command in (None, "serve"):
        return cmd_serve(
            getattr(args, "host", "127.0.0.1"),
            getattr(args, "port", 8080),
            trust_dir,
            db_override=db_override,
            shadow=bool(getattr(args, "shadow", False)),
            seed_demo=bool(getattr(args, "seed_demo", False)),
        )

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

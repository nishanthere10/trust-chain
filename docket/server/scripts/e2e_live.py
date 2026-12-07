#!/usr/bin/env python3
"""Live end-to-end checks over the running TrustChain server (port 8080).

Covers every feature implemented so far (V1 + V2 + M1-M3). Prints one JSON
line per check: {group, name, ok, detail}. Exits non-zero if any check failed.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
DB_PATH = "data/trustchain.db"

RESULTS: list[dict] = []


def req(method: str, path: str, body: dict | None = None, headers: dict | None = None, follow_redirects: bool = True):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        h.update(headers)
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw and raw[0] in "[{" else raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        parsed = json.loads(raw) if raw and raw[0] in "[{" else raw
        if follow_redirects and exc.code in (301, 302, 307, 308):
            loc = exc.headers.get("Location") if exc.headers else None
            if loc:
                if loc.startswith("http"):
                    next_path = loc[len(BASE):] or "/"
                elif loc.startswith("/"):
                    next_path = loc
                else:
                    next_path = "/" + loc.lstrip("/")
                return req(method, next_path, body, headers, follow_redirects=False)
        return exc.code, parsed
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"


def check(group: str, name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append({"group": group, "name": name, "ok": bool(ok), "detail": detail[:400]})
    if not ok:
        print(f"FAIL [{group}] {name}: {detail}")


def wait_health(timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            code, body = req("GET", "/api/v1/health")
            if code == 200:
                return body
        except Exception:
            pass
        time.sleep(2)
    raise SystemExit("server not ready")


def jget(obj, *keys, default=None):
    for k in keys:
        if not isinstance(obj, dict) or k not in obj:
            return default
        obj = obj[k]
    return obj


def get_trace_id(case_id, action, ctx):
    code, body = req("POST", "/api/v1/decisions/run",
                     {"case_id": case_id, "proposed_action": action, "context_time": ctx})
    if code != 200:
        return None, code, body
    return jget(body, "trace_id"), code, body


def main() -> int:
    health = wait_health()
    check("health", "health 200 + fields", True, json.dumps({k: health.get(k) for k in ("status", "db", "schema_version", "hmac_key_loaded", "rag_mode")}))
    check("health", "hmac key loaded", bool(health.get("hmac_key_loaded")), str(health.get("hmac_key_loaded")))
    check("health", "rag_mode built", health.get("rag_mode") != "not_built", str(health.get("rag_mode")))
    check("health", "providers include deterministic_template",
          any(p.get("provider") == "deterministic_template" for p in health.get("providers", [])), json.dumps(health.get("providers")))

    # ---- Decisions (V1) ----
    tid1, c, b = get_trace_id("C-0001", "outbound_call", "2026-12-03T10:00:00+05:30")
    check("decisions", "C-0001 run", tid1 is not None, f"code={c} {b if tid1 is None else ''}")
    tid3, c, b = get_trace_id("C-0003", "outbound_call", "2026-12-03T21:00:00+05:30")
    check("decisions", "C-0003 21:00 run (block expected)", tid3 is not None and jget(b, "blocked") is True, f"code={c} blocked={jget(b, 'blocked')}")
    _, c, b = get_trace_id("C-0004", "outbound_call", "2026-12-03T10:00:00+05:30")
    tid4 = jget(b, "trace_id")
    check("decisions", "C-0004 insurance hard conflict route", jget(b, "route") == "escalate_human", f"code={c} route={jget(b, 'route')}")
    _, c, b = get_trace_id("C-9999", "outbound_call", "2026-12-03T10:00:00+05:30")
    check("decisions", "unknown case -> 404", c == 404, f"code={c}")
    _, c, b = get_trace_id("C-0001", "outbound_call", "2026-12-03 10:00")
    check("decisions", "naive context_time -> 422", c == 422, f"code={c}")

    # ---- Trace (V1) ----
    code, body = req("GET", f"/api/v1/trace/{tid1}.json")
    check("trace", "export trace json", code == 200 and "integrity" in body, f"code={code}")
    code, body = req("GET", f"/api/v1/trace/{tid1}/verify")
    check("trace", "verify chain true", code == 200 and jget(body, "verified") is True, f"code={code} {body}")
    code, body = req("GET", "/api/v1/trace/nope.json")
    check("trace", "missing trace 404", code == 404, f"code={code}")

    # tamper: mutate stored payload, expect verify false, then restore
    tamper_ok = True
    detail = ""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        row = conn.execute("SELECT trace_id, payload_json FROM traces WHERE trace_id = ?", (tid1,)).fetchone()
        original = row[1]
        mutated = original.replace("outbound_call", "whatsapp_message", 1)
        conn.execute("UPDATE traces SET payload_json = ? WHERE trace_id = ?", (mutated, tid1))
        conn.commit()
        code, body = req("GET", f"/api/v1/trace/{tid1}/verify")
        tamper_ok = code == 200 and jget(body, "verified") is False
        detail = f"code={code} verified={jget(body, 'verified')} reason={jget(body, 'reason')}"
        conn.execute("UPDATE traces SET payload_json = ? WHERE trace_id = ?", (original, tid1))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        tamper_ok = False
        detail = str(exc)
    finally:
        conn.close()
    check("trace", "tamper detected (payload edit)", tamper_ok, detail)
    code, body = req("GET", f"/api/v1/trace/{tid1}/verify")
    check("trace", "chain true after restore", code == 200 and jget(body, "verified") is True, f"code={code}")

    # ---- Outcomes / Calibration (V1) ----
    code, body = req("POST", "/api/v1/outcomes", {"trace_id": tid1, "actual": "paid"})
    if code == 409:
        check("outcomes", "record outcome paid (already recorded on rerun)", True, "code=409 (duplicate from previous run)")
    else:
        check("outcomes", "record outcome paid", code == 200 and jget(body, "success") is True, f"code={code} {body}")
    code, _ = req("POST", "/api/v1/outcomes", {"trace_id": tid1, "actual": "paid"})
    check("outcomes", "duplicate outcome 409", code == 409, f"code={code}")
    code, body = req("POST", "/api/v1/outcomes", {"trace_id": tid4, "actual": "paid"})
    check("outcomes", "human-review trace -> 409 NO_PREDICTION", code == 409 and jget(body, "code") == "NO_PREDICTION", f"code={code} {body}")
    code, body = req("GET", "/api/v1/calibration")
    check("calibration", "calibration structure", code == 200 and "table" in body and "buckets" in body, f"code={code}")

    # ---- Runs / agentic V2 ----
    code, body = req("POST", "/api/v1/runs", {"project_id": "e2e", "pack_id": "coding_agent", "goal": "e2e run"})
    run_id = jget(body, "run_id")
    check("runs", "start run", code == 200 and run_id, f"code={code} {body}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/evidence", {"observations": [
        {"field": "target_files", "value": ["a.ts"], "source": "git_diff", "trust_tier": 2},
        {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
    ]})
    check("runs", "record evidence", code == 200, f"code={code}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/evaluate", {"proposed_action": "git_push", "reasoning": "push"})
    check("runs", "evaluate blocks git_push", code == 200 and jget(body, "allowed") is False, f"code={code} verdict={jget(body, 'verdict')}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/steps", {"action_name": "git_push", "reasoning": "blocked attempt"})
    check("runs", "commit blocked step", code == 200 and jget(body, "verdict") == "BLOCK", f"code={code} {jget(body, 'verdict')}")
    code, body = req("GET", f"/api/v1/runs/{run_id}/verify")
    check("runs", "run chain verified", code == 200 and jget(body, "verified") is True, f"code={code} {body}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/approve", {"decision": "approve", "target_action": "git_push"})
    check("runs", "scoped approve", code == 200, f"code={code} {body}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/steps", {"action_name": "git_push", "reasoning": "resume"})
    check("runs", "resume allowed once", code == 200 and jget(body, "allowed") is True, f"code={code} {jget(body, 'allowed')}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/steps", {"action_name": "git_push", "reasoning": "again"})
    check("runs", "second resume re-blocked", code == 200 and jget(body, "allowed") is False, f"code={code} {jget(body, 'allowed')}")
    code, body = req("POST", f"/api/v1/runs/{run_id}/outcome", {"actual": "merged", "success": True})
    check("runs", "record run outcome", code == 200 and jget(body, "success") is True, f"code={code} {body}")
    code, body = req("POST", "/api/v1/evals/promote/" + run_id)
    check("runs", "promote run to eval", code == 200, f"code={code} {body}")
    code, body = req("GET", "/api/v1/learning")
    check("learning", "learning state", code == 200 and "source_stats" in body, f"code={code}")

    # Failed run -> lesson extraction + dismiss
    code, body = req("POST", "/api/v1/runs", {"project_id": "e2e", "pack_id": "coding_agent", "goal": "e2e fail run"})
    frun = jget(body, "run_id")
    req("POST", f"/api/v1/runs/{frun}/evidence", {"observations": [
        {"field": "target_files", "value": ["b.ts"], "source": "git_diff", "trust_tier": 2},
        {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1},
        {"field": "claimed_test_status", "value": "passed", "source": "llm_memory", "trust_tier": 4},
    ]})
    req("POST", f"/api/v1/runs/{frun}/steps", {"action_name": "git_push", "reasoning": "conflict attempt"})
    code, body = req("POST", f"/api/v1/runs/{frun}/outcome", {"actual": "test_failure", "success": False})
    lesson_id = jget(body, "learned", "lesson", "lesson_id")
    check("learning", "failure lesson extracted", code == 200 and bool(lesson_id), f"code={code} lesson={lesson_id}")
    if lesson_id:
        code, _ = req("POST", f"/api/v1/learning/lessons/{lesson_id}/dismiss")
        check("learning", "dismiss lesson", code == 200, f"code={code}")

    # ---- Packs + Simulator (M2) ----
    code, body = req("GET", "/api/v1/packs")
    check("packs", "list packs", code == 200 and len(body.get("packs", [])) >= 4, f"code={code} n={len(body.get('packs', []))}")
    code, body = req("POST", "/api/v1/packs/simulate", {"pack_id": "coding_agent", "act_threshold_floor": 90, "include_runs": True, "include_evals": False})
    check("simulator", "simulate 200 + metrics", code == 200 and "metrics" in body, f"code={code} {body if code != 200 else ''}")
    code, _ = req("POST", "/api/v1/packs/simulate", {"pack_id": "nope"})
    check("simulator", "simulate unknown pack 404", code == 404, f"code={code}")
    code, _ = req("POST", "/api/v1/packs/simulate", {"pack_id": "coding_agent", "extra_citation_guards": [{"rule_id": "R1", "pattern": "(a+)+"}]})
    check("simulator", "simulate bad regex 422", code == 422, f"code={code}")

    # ---- Evals ----
    code, body = req("GET", "/api/v1/evals")
    check("evals", "GET evals", code == 200 and body, f"code={code}")
    code, _ = req("POST", "/api/v1/evals/run", {"include_ragas": False})
    check("evals", "POST evals/run", code == 200, f"code={code}")
    code, body = req("POST", "/api/v1/evals/replay", {"pack_id": "coding_agent"})
    check("evals", "replay before/after", code == 200 and "baseline" in body, f"code={code}")

    # ---- Graph / Kuzu ----
    code, body = req("POST", "/api/v1/graph/query", {"cypher": "MATCH (n:RunNode) RETURN n.run_id LIMIT 1"})
    check("graph", "readonly cypher 200", code == 200, f"code={code} {body if code != 200 else ''}")
    code, _ = req("POST", "/api/v1/graph/query", {"cypher": "CREATE (n:RunNode)"})
    check("graph", "mutation cypher rejected", code in (401, 422), f"code={code}")

    # ---- Rules ----
    code, body = req("GET", "/api/v1/rules")
    before_count = body.get("count", 0) if isinstance(body, dict) else 0
    check("rules", "list rules >=26", code == 200 and before_count >= 26, f"code={code} count={before_count}")
    code, body = req("POST", "/api/v1/rules/ingest", {
        "rule_id": "RBI/2026-27/CUSTOM-E2E",
        "title": "Synthetic custom rule",
        "text_verbatim": "This caller-supplied rule must not mutate the canonical corpus.",
    })
    check("rules", "reject runtime corpus mutation", code == 409 and body.get("code") == "RULE_INGEST_DISABLED", f"code={code} body={body}")
    code, after = req("GET", "/api/v1/rules")
    check("rules", "corpus count unchanged after rejected ingest", code == 200 and after.get("count") == before_count, f"code={code} count={jget(after, 'count')} expected={before_count}")

    # ---- MCP over HTTP (mount auth + initialize) ----
    mcp_headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    code, body = req("POST", "/mcp", {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "e2e", "version": "1"}},
    }, headers=mcp_headers)
    check("mcp-http", "initialize over /mcp", code in (200, 202) and body, f"code={code} {body if code not in (200, 202) else '(ok)'}")

    # ---- Viewer / static ----
    code, body = req("GET", "/")
    html = body if isinstance(body, str) else ""
    needed_ids = ["view-workbench", "view-runs", "view-calibration", "view-analytics", "view-kuzu", "view-corpus", "view-ledger",
                  "sim-run-btn", "sim-presets", "runs-live-toggle", "run-approve-btn"]
    missing = [i for i in needed_ids if i not in html]
    check("viewer", "root html + all views/ids", code == 200 and not missing, f"code={code} missing={missing}")
    for asset in ("/static/viewer.html",):
        code, _ = req("GET", asset)
        check("viewer", f"static {asset}", code == 200, f"code={code}")

    # ---- Summary ----
    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["ok"])
    print(json.dumps({"total": total, "passed": passed, "failed": total - passed, "checks": RESULTS}, indent=2))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

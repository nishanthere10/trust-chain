from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = ROOT / "trustchain" / "server"
SDK_ROOT = ROOT / "trustchain" / "packages" / "sdk-py"
EXAMPLE_ROOT = ROOT / "examples" / "rbi-decision-agent"
BROWSER_CHECK = ROOT / ".forge" / "sdk-linked-decision-browser.mjs"
TEST_KEY = "b" * 64
TEST_TOKEN = "synthetic-sdk-linked-test-token"
CASE_ID = "C-0006"
ACTION = "in_person_visit"
CONTEXT_TIME = "2026-12-02T10:00:00+05:30"


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'} {name}{f' — {detail}' if detail else ''}")
    if not ok:
        raise AssertionError(name + (f": {detail}" if detail else ""))


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def request_json(url: str, *, token: str | None = None, timeout: float = 3.0) -> dict:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        value = json.loads(response.read().decode("utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"Unexpected JSON response from {url}")
    return value


def wait_health(url: str, process: subprocess.Popen, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"TrustChain server exited with code {process.returncode}")
        try:
            if request_json(url, timeout=2.0).get("status") == "ok":
                return
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(0.2)
    raise TimeoutError("TrustChain server did not become healthy")


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def caller_environment(base_url: str, temp_root: Path, **overrides: str) -> dict[str, str]:
    env = os.environ.copy()
    for name in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GROQ_API_KEY",
        "TRUSTCHAIN_TRACE_API_TOKEN",
        "TRUSTCHAIN_SERVER_URL",
        "TRUSTCHAIN_TRACE_URL",
    ):
        env.pop(name, None)
    env.update(
        {
            "TRUSTCHAIN_SERVER_URL": base_url,
            "TRUSTCHAIN_TRACE_URL": base_url,
            "TRUSTCHAIN_PROJECT_ID": "synthetic-sdk-linked-decision",
            "TRUSTCHAIN_API_TOKEN": TEST_TOKEN,
            "TRUSTCHAIN_TRACE_TIMEOUT_SECONDS": "0.25",
            "HF_HUB_OFFLINE": "1",
            "OLLAMA_URL": "http://127.0.0.1:1",
            "TC_VERIFY_ARTIFACT_DIR": str(temp_root),
        }
    )
    env.update(overrides)
    return env


def run_caller(python: Path, base_url: str, temp_root: Path, *args: str, **overrides: str) -> dict:
    env = caller_environment(base_url, temp_root, **overrides)
    command = [str(python), str(EXAMPLE_ROOT / "demo.py"), "--case-id", CASE_ID, "--action", ACTION, "--context-time", CONTEXT_TIME, *args]
    completed = subprocess.run(
        command,
        cwd=temp_root,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"Caller failed ({completed.returncode}): {completed.stderr.strip()} {completed.stdout.strip()}")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Caller did not return JSON: {completed.stdout[:300]}") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Caller returned an unexpected JSON value")
    return result


def normalized_decision(result: dict) -> dict:
    decision = result["decision"]
    return {
        key: decision.get(key)
        for key in (
            "case_id",
            "route",
            "blocked",
            "final_action",
            "rule_ids",
            "confidence",
            "decision_api_status",
            "citation_gate_passed",
            "citation_gate_result",
            "response_message_sha256",
        )
    }


def no_content_or_secret(value) -> bool:
    forbidden_keys = {"input", "output", "prompt", "answer", "authorization", "api_token", "access_token", "password", "secret"}
    if isinstance(value, dict):
        return all(str(key).lower() not in forbidden_keys and no_content_or_secret(child) for key, child in value.items())
    if isinstance(value, list):
        return all(no_content_or_secret(item) for item in value)
    if isinstance(value, str):
        return TEST_TOKEN not in value and "Bearer " not in value
    return True


class StalledHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.server.request_started.set()
        self.server.release_response.wait(3.0)
        try:
            self.send_response(503)
            self.end_headers()
        except OSError:
            pass

    def log_message(self, *_args) -> None:
        return


def verify_capture_equivalence(consumer_python: Path, base_url: str, temp_root: Path) -> dict:
    normal = run_caller(consumer_python, base_url, temp_root)
    disabled = run_caller(consumer_python, base_url, temp_root, "--no-capture")
    bad_token = run_caller(
        consumer_python,
        base_url,
        temp_root,
        TRUSTCHAIN_TRACE_API_TOKEN="deliberately-invalid-synthetic-token",
    )
    unavailable = run_caller(
        consumer_python,
        base_url,
        temp_root,
        TRUSTCHAIN_TRACE_URL=f"http://127.0.0.1:{free_port()}",
    )

    stalled = ThreadingHTTPServer(("127.0.0.1", 0), StalledHandler)
    stalled.daemon_threads = True
    stalled.request_started = threading.Event()
    stalled.release_response = threading.Event()
    stalled_thread = threading.Thread(target=stalled.serve_forever, daemon=True)
    stalled_thread.start()
    try:
        stalled_url = f"http://127.0.0.1:{stalled.server_address[1]}"
        stalled_result = run_caller(
            consumer_python,
            base_url,
            temp_root,
            TRUSTCHAIN_TRACE_URL=stalled_url,
        )
        check("stalled generic trace endpoint was reached", stalled.request_started.wait(2.0))
    finally:
        stalled.release_response.set()
        stalled.shutdown()
        stalled.server_close()
        stalled_thread.join(timeout=3)

    reference = normalized_decision(normal)
    for label, result in (("capture disabled", disabled), ("bad trace token", bad_token), ("unavailable trace API", unavailable), ("stalled trace API", stalled_result)):
        check(f"decision fields match with {label}", normalized_decision(result) == reference)
    check("decision result is available when capture is disabled", disabled["decision"]["decision_api_status"] == 200)
    check("capture disabled is reported accurately", disabled["generic_trace"]["capture_status"] == "disabled")
    check("bad trace token is a visible capture failure", bad_token["generic_trace"]["capture_status"] in ("failed", "partial"))
    check("unavailable trace API is a visible capture failure", unavailable["generic_trace"]["capture_status"] in ("failed", "partial"))
    check("stalled trace API is a visible capture failure", stalled_result["generic_trace"]["capture_status"] in ("failed", "partial"))
    check("stalled capture fails within a bounded request timeout", stalled_result["generic_trace"]["capture_duration_ms"] < 1500, f"{stalled_result['generic_trace']['capture_duration_ms']} ms; SDK timeout is per request")
    check("normal capture completes", normal["generic_trace"]["capture_status"] == "complete")
    check("normalized comparison includes response status and message digest", reference["decision_api_status"] == 200 and len(reference["response_message_sha256"] or "") == 64)
    return normal


def verify_saved_trace(base_url: str, result: dict) -> tuple[str, str, int, int, int]:
    decision = result["decision"]
    outcome = result["outcome"]
    generic = result["generic_trace"]
    legacy_id = decision["legacy_decision_trace_id"]
    generic_id = generic["trace_id"]
    check("legacy decision and SDK trace IDs remain distinct", bool(legacy_id) and bool(generic_id) and legacy_id != generic_id)
    check("decision HMAC verifies", decision["decision_hmac_verified"] is True)
    check("explicit synthetic outcome verifies", outcome and outcome["synthetic"] is True and outcome["verified"] is True)
    before = outcome["calibration_sample_count_before"]
    after = outcome["calibration_sample_count_after"]
    check("verified calibration count increments by one", isinstance(before, int) and isinstance(after, int) and after == before + 1)

    page = request_json(f"{base_url}/api/v1/debug/traces/{generic_id}?after_seq=0&limit=100", token=TEST_TOKEN)
    verification = request_json(f"{base_url}/api/v1/debug/traces/{generic_id}/verify", token=TEST_TOKEN)
    check("generic trace HMAC and completeness verify", verification.get("integrity_verified") is True and verification.get("complete") is True)
    events = page.get("events") or []
    event_payload = json.dumps(page, sort_keys=True)
    check("generic trace contains no prompts, answers, or secrets", no_content_or_secret(page) and TEST_TOKEN not in event_payload)

    decision_event = next((row.get("event", {}) for row in events if (row.get("event", {}).get("attributes") or {}).get("event_type") == "decision_result"), None)
    check("SDK root event links the actual legacy decision ID", bool(decision_event) and decision_event["attributes"].get("legacy_decision_trace_id") == legacy_id)
    check("SDK event carries the measured decision API status", bool(decision_event) and decision_event["attributes"].get("decision_api_status") == decision["decision_api_status"])
    stage_rows = [row for row in events if (row.get("event", {}).get("attributes") or {}).get("event_type") == "decision_stage"]
    stage_spans = decision.get("stage_spans") or []
    check("SDK trace records every returned decision span", len(stage_rows) == len(stage_spans) and len(stage_spans) > 0)
    by_span_id = {row["event"]["attributes"].get("legacy_span_id"): row for row in stage_rows}
    for span in stage_spans:
        captured = by_span_id.get(span.get("id"))
        if not captured:
            check(f"decision span {span.get('id')} is present", False)
            continue
        event = captured["event"]
        attrs = event.get("attributes") or {}
        check(f"span {span.get('id')} preserves returned order/status/duration", event.get("name") == span.get("name") and attrs.get("decision_status") == span.get("status") and event.get("duration_ms") == span.get("duration_ms") and attrs.get("summary") == span.get("summary"))
    outcome_event = next((row for row in events if (row.get("event", {}).get("attributes") or {}).get("event_type") == "synthetic_outcome"), None)
    outcome_attrs = (outcome_event or {}).get("event", {}).get("attributes") or {}
    check("SDK outcome event is signed and parented to the decision", bool(outcome_event) and outcome_event.get("parent_event_id") == decision_event.get("event_id"))
    check("SDK outcome event carries verified ledger and calibration values", outcome_attrs.get("synthetic") is True and outcome_attrs.get("outcome_integrity_verified") is True and outcome_attrs.get("calibration_integrity_verified") is True and outcome_attrs.get("calibration_sample_count_before") == before and outcome_attrs.get("calibration_sample_count_after") == after)

    calibration = request_json(f"{base_url}/api/v1/calibration")
    check("calibration endpoint reports a verified ledger", calibration.get("integrity", {}).get("verified") is True)
    return legacy_id, generic_id, before, after, len(stage_spans)


def main() -> int:
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Run this verifier with trustchain/server/.venv Python 3.12")
    if not (SERVER_ROOT / "app" / "main.py").is_file() or not (SDK_ROOT / "pyproject.toml").is_file():
        raise RuntimeError("TrustChain server or Python SDK source is missing")

    server_process = None
    with tempfile.TemporaryDirectory(prefix="trustchain-sdk-linked-") as temp_dir:
        temp_root = Path(temp_dir)
        db_path = temp_root / "synthetic.sqlite3"
        wheel_dir = temp_root / "wheelhouse"
        consumer_root = temp_root / "consumer"
        wheel_dir.mkdir()

        env = os.environ.copy()
        for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GROQ_API_KEY", "TRUSTCHAIN_TRACE_API_TOKEN"):
            env.pop(name, None)
        env.update(
            {
                "TRUSTCHAIN_DB_PATH": str(db_path),
                "TRUSTCHAIN_HMAC_KEY": TEST_KEY,
                "TRUSTCHAIN_API_TOKEN": TEST_TOKEN,
                "PYTEST_CURRENT_TEST": "sdk-linked-decision-verification",
                "HF_HUB_OFFLINE": "1",
                "OLLAMA_URL": "http://127.0.0.1:1",
            }
        )

        subprocess.run([sys.executable, "-c", "from scripts.seed import seed; seed()"], cwd=SERVER_ROOT, env=env, check=True, timeout=60)
        subprocess.run(["uv", "build", "--wheel", "--out-dir", str(wheel_dir)], cwd=SDK_ROOT, env=env, check=True, timeout=120)
        wheel = next(wheel_dir.glob("*.whl"), None)
        if wheel is None:
            raise RuntimeError("uv build did not produce a Python SDK wheel")
        subprocess.run([sys.executable, "-m", "venv", str(consumer_root)], check=True, timeout=120)
        consumer_python = consumer_root / "Scripts" / "python.exe"
        subprocess.run([str(consumer_python), "-m", "pip", "install", "--no-deps", str(wheel)], check=True, timeout=120)
        subprocess.run(
            [str(consumer_python), "-c", "import pathlib, trustchain_debug; print(pathlib.Path(trustchain_debug.__file__).resolve())"],
            cwd=temp_root,
            check=True,
            timeout=30,
        )
        check("fresh consumer imports the installed local SDK wheel", True)

        port = free_port()
        base_url = f"http://127.0.0.1:{port}"
        server_code = (
            "from app.ai.rag import RetrievalIndex; "
            "RetrievalIndex._build_dense = lambda self: False; "
            "import app.main, uvicorn; "
            f'uvicorn.run(app.main.app, host="127.0.0.1", port={port}, log_level="warning")'
        )
        server_process = subprocess.Popen(
            [sys.executable, "-c", server_code],
            cwd=SERVER_ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_health(f"{base_url}/api/v1/health", server_process)
            normal = verify_capture_equivalence(consumer_python, base_url, temp_root)
            # A separate known-clean synthetic case exercises the non-blocked route.
            allowed = run_caller(
                consumer_python,
                base_url,
                temp_root,
                "--no-capture",
                "--case-id",
                "C-0001",
                "--action",
                "outbound_call",
                TRUSTCHAIN_API_TOKEN=TEST_TOKEN,
            )
            check("separate synthetic allowed/verify path is exercised", allowed["decision"]["decision_api_status"] == 200 and allowed["decision"]["blocked"] is False)
            outcome_result = run_caller(consumer_python, base_url, temp_root, "--synthetic-outcome", "paid")
            legacy_id, generic_id, before, after, span_count = verify_saved_trace(base_url, outcome_result)

            rule_id = "RBI/2026-27/223:454L"
            rules = json.loads((ROOT / "requirements" / "05-rbi-guidelines.json").read_text(encoding="utf-8"))
            rule = next((item for item in rules if item.get("rule_id") == rule_id), None)
            check("displayed RBI ID exists in the canonical rules corpus", rule is not None)
            check("canonical RBI text matches the selected visit rule", bool(rule) and "at least one day prior" in rule.get("text_verbatim", ""))
            check("blocked synthetic case records the canonical visit rule", rule_id in outcome_result["decision"]["rule_ids"] and outcome_result["decision"]["blocked"] is True)

            env_browser = os.environ.copy()
            env_browser["TC_TEST_TOKEN"] = TEST_TOKEN
            env_browser["TC_VERIFY_ARTIFACT_DIR"] = str(temp_root)
            subprocess.run(
                ["node", str(BROWSER_CHECK), base_url, CASE_ID, legacy_id, generic_id, str(before), str(after), str(span_count)],
                cwd=ROOT,
                env=env_browser,
                check=True,
                timeout=180,
            )
            check("actual Edge viewer journey completed against the temporary server", True)
        finally:
            stop(server_process)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

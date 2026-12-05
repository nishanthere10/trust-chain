from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER_ROOT = ROOT / "trustchain" / "server"
CHATBOT_ROOT = ROOT / "apps" / "rbi-rag-chatbot"
SDK_ROOT = ROOT / "trustchain" / "packages" / "sdk-py"
SERVER_PYTHON = SERVER_ROOT / ".venv" / "Scripts" / "python.exe"
CHATBOT_PYTHON = CHATBOT_ROOT / ".venv" / "Scripts" / "python.exe"
TEST_KEY = "a" * 64
TEST_TOKEN = "synthetic-operator-token"
QUESTION = "What are the permitted contact hours in the RBI circular?"


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def request_json(
    url: str,
    *,
    payload: dict | None = None,
    bearer: str | None = None,
    timeout: float = 3,
) -> dict:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST" if payload is not None else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_for_health(url: str, process: subprocess.Popen, timeout: float = 60) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"service exited early with code {process.returncode}")
        try:
            health = request_json(url)
            if health.get("status") == "ok":
                return health
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            time.sleep(0.2)
    raise TimeoutError(f"health check timed out: {url}")


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def start_chatbot(port: int, env: dict[str, str], project_root: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [
            str(CHATBOT_PYTHON),
            "-m",
            "uvicorn",
            "chatbot.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=project_root,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def post_question(url: str) -> dict:
    return request_json(f"{url}/api/chat", payload={"question": QUESTION}, timeout=15)


def main() -> int:
    if not SERVER_PYTHON.is_file() or not CHATBOT_PYTHON.is_file():
        raise RuntimeError("Run uv sync in trustchain/server and apps/rbi-rag-chatbot first")

    server_process = chatbot_process = None
    with tempfile.TemporaryDirectory(prefix="trustchain-rag-compat-") as temp_dir:
        temp = Path(temp_dir)
        wheel_dir = temp / "wheel"
        wheel_install = temp / "installed-sdk"
        project_copy = temp / "existing-rag-project"
        shutil.copytree(CHATBOT_ROOT / "chatbot", project_copy / "chatbot")
        wheel_dir.mkdir()
        subprocess.run(
            ["uv", "build", "--wheel", "--out-dir", str(wheel_dir)],
            cwd=SDK_ROOT,
            check=True,
            timeout=120,
        )
        wheel = next(wheel_dir.glob("*.whl"))
        subprocess.run(
            ["uv", "pip", "install", "--target", str(wheel_install), "--no-deps", str(wheel)],
            cwd=SDK_ROOT,
            check=True,
            timeout=120,
        )

        server_port = free_port()
        chatbot_port = free_port()
        server_url = f"http://127.0.0.1:{server_port}"
        chatbot_url = f"http://127.0.0.1:{chatbot_port}"

        server_env = os.environ.copy()
        server_env.update(
            {
                "TRUSTCHAIN_DB_PATH": str(temp / "isolated.db"),
                "TRUSTCHAIN_HMAC_KEY": TEST_KEY,
                "TRUSTCHAIN_API_TOKEN": TEST_TOKEN,
                "PYTEST_CURRENT_TEST": "rag-wheel-compatibility-verification",
                "HF_HUB_OFFLINE": "1",
            }
        )
        chatbot_env = server_env.copy()
        chatbot_env.pop("PYTEST_CURRENT_TEST", None)
        chatbot_env.update(
            {
                "TRUSTCHAIN_TRACE_URL": server_url,
                "TRUSTCHAIN_PROJECT_ID": "synthetic-wheel-compatibility",
                "TRUSTCHAIN_TRACE_TIMEOUT_SECONDS": "0.5",
                "RBI_CHATBOT_DENSE": "false",
                "RBI_CHATBOT_RERANKER": "false",
                "OLLAMA_URL": "http://127.0.0.1:1",
                "OLLAMA_TIMEOUT_SECONDS": "0.5",
            }
        )
        existing_pythonpath = chatbot_env.get("PYTHONPATH", "")
        chatbot_env["PYTHONPATH"] = os.pathsep.join(
            part for part in (str(wheel_install), str(project_copy), existing_pythonpath) if part
        )

        probe = subprocess.run(
            [
                str(CHATBOT_PYTHON),
                "-c",
                "import chatbot, trustchain_debug; print(chatbot.__file__); print(trustchain_debug.__file__)",
            ],
            cwd=project_copy,
            env=chatbot_env,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        app_origin, sdk_origin = map(Path, probe.stdout.strip().splitlines())
        if not app_origin.resolve().is_relative_to(project_copy.resolve()):
            raise AssertionError(f"chatbot imported app source outside the temporary project: {app_origin}")
        if not sdk_origin.resolve().is_relative_to(wheel_install.resolve()):
            raise AssertionError(f"chatbot imported SDK outside the built wheel target: {sdk_origin}")

        try:
            server_process = subprocess.Popen(
                [
                    "uv",
                    "run",
                    "trustchain",
                    "serve",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(server_port),
                    "--dir",
                    str(temp / ".trustchain"),
                ],
                cwd=SERVER_ROOT,
                env=server_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_for_health(f"{server_url}/api/v1/health", server_process)

            chatbot_process = start_chatbot(chatbot_port, chatbot_env, project_copy)
            health = wait_for_health(f"{chatbot_url}/api/health", chatbot_process)
            assert health["trace_enabled"] is True
            assert health["retrieval_mode"] == "bm25_only"
            with urllib.request.urlopen(f"{chatbot_url}/", timeout=3) as page:
                page_html = page.read().decode("utf-8")
                assert page.status == 200 and 'id="chat-form"' in page_html
                assert "</script> form" not in page_html

            result = post_question(chatbot_url)
            trace_id = result["trace"]["trace_id"]
            assert result["trace"]["capture_status"] == "complete"
            assert result["trace"]["viewer_url"] == f"{server_url}/"
            assert result["metrics"]["generation_status"] == "retrieval_fallback"
            assert result["metrics"]["context_precision"] is None
            assert result["metrics"]["input_tokens"] is None
            assert result["metrics"]["output_tokens"] is None
            assert result["metrics"]["trace_capture_ms"] >= 0
            assert result["metrics"]["request_ms"] >= result["metrics"]["pipeline_ms"]
            assert result["answer"]

            trace = request_json(
                f"{server_url}/api/v1/debug/traces/{trace_id}", bearer=TEST_TOKEN
            )
            verification = request_json(
                f"{server_url}/api/v1/debug/traces/{trace_id}/verify", bearer=TEST_TOKEN
            )
            events = [item["event"] for item in trace["events"]]
            event_names = {item["name"] for item in events}
            assert trace["event_count"] == len(events) == 7
            assert trace["manifest"]["app_name"] == "rbi-rag-chatbot"
            assert trace["manifest"]["content_mode"] == "metadata_only"
            assert events[0]["name"] == "chat_request"
            assert events[0]["attributes"]["generation_status"] == "retrieval_fallback"
            assert all(item["parent_event_id"] == events[0]["event_id"] for item in events[1:])
            assert all("input" not in item and "output" not in item for item in events)
            assert {
                "chat_request",
                "bm25_search",
                "dense_embedding",
                "rrf_fusion",
                "flashrank_reranking",
                "context_assembly",
                "answer_generation",
            } <= event_names
            assert verification["integrity_verified"] is True
            assert QUESTION not in json.dumps(trace)
            assert result["answer"] not in json.dumps(trace)

            browser_env = os.environ.copy()
            browser_env.update({"RBI_CHATBOT_URL": chatbot_url, "TRUSTCHAIN_URL": server_url})
            subprocess.run(
                ["node", str(ROOT / ".forge" / "rag-chatbot-browser-check.mjs")],
                cwd=ROOT,
                env=browser_env,
                check=True,
                timeout=60,
            )

            stop(chatbot_process)
            chatbot_process = None
            disabled_env = chatbot_env.copy()
            disabled_env.pop("TRUSTCHAIN_TRACE_URL", None)
            chatbot_process = start_chatbot(chatbot_port, disabled_env, project_copy)
            disabled_health = wait_for_health(f"{chatbot_url}/api/health", chatbot_process)
            assert disabled_health["trace_enabled"] is False
            disabled = post_question(chatbot_url)
            assert disabled["answer"] == result["answer"]
            assert disabled["trace"]["capture_status"] == "disabled"
            assert disabled["metrics"]["trace_capture_ms"] is None

            stop(chatbot_process)
            chatbot_process = None
            wrong_auth_env = chatbot_env.copy()
            wrong_auth_env["TRUSTCHAIN_API_TOKEN"] = "synthetic-wrong-token"
            chatbot_process = start_chatbot(chatbot_port, wrong_auth_env, project_copy)
            wait_for_health(f"{chatbot_url}/api/health", chatbot_process)
            wrong_auth = post_question(chatbot_url)
            assert wrong_auth["answer"] == result["answer"]
            assert wrong_auth["trace"]["capture_status"] == "failed"
            assert "401" in wrong_auth["trace"]["error"]

            stop(chatbot_process)
            chatbot_process = None
            offline_env = chatbot_env.copy()
            offline_env["TRUSTCHAIN_TRACE_URL"] = "http://127.0.0.1:1"
            offline_env["TRUSTCHAIN_API_TOKEN"] = ""
            chatbot_process = start_chatbot(chatbot_port, offline_env, project_copy)
            wait_for_health(f"{chatbot_url}/api/health", chatbot_process)
            offline = post_question(chatbot_url)
            assert offline["answer"] == result["answer"]
            assert offline["trace"]["capture_status"] == "failed"

            print(
                "PASS: chatbot source ran from a temporary external-project folder on Python 3.12 and imported the temporary SDK wheel; "
                f"retrieval_mode={health['retrieval_mode']}; {len(events)} parent-linked "
                "metadata-only events; correct bearer auth; integrity_verified=true; "
                "browser chat and configured viewer URL passed; disabled, wrong-token, and "
                "offline capture left the answer available; generation/token/quality gaps stayed explicit"
            )
            print(
                "Single-request smoke timings (not a benchmark): "
                f"pipeline={result['metrics']['pipeline_ms']} ms, "
                f"trace_capture={result['metrics']['trace_capture_ms']} ms, "
                f"request={result['metrics']['request_ms']} ms"
            )
            return 0
        finally:
            stop(chatbot_process)
            stop(server_process)


if __name__ == "__main__":
    raise SystemExit(main())

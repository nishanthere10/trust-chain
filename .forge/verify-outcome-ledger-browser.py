from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "trustchain" / "server"
BROWSER_CHECK = ROOT / ".forge" / "outcome-ledger-browser.mjs"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_health(url: str, process: subprocess.Popen, timeout: float = 90) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"server exited early with code {process.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (OSError, urllib.error.URLError):
            time.sleep(0.25)
    raise TimeoutError("TrustChain server health endpoint did not become ready")


def main() -> int:
    port = free_port()
    with tempfile.TemporaryDirectory(prefix="trustchain-outcome-ui-") as temp_dir:
        env = os.environ.copy()
        env["TRUSTCHAIN_DB_PATH"] = str(Path(temp_dir) / "synthetic.sqlite3")
        env["TRUSTCHAIN_HMAC_KEY"] = "a1" * 32
        env["PYTEST_CURRENT_TEST"] = "outcome-ledger-browser-check"
        for secret_name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GROQ_API_KEY", "TRUSTCHAIN_API_TOKEN"):
            env.pop(secret_name, None)

        subprocess.run(
            [sys.executable, "-c", "from scripts.seed import seed; seed()"],
            cwd=SERVER,
            env=env,
            check=True,
            timeout=60,
        )
        server_code = (
            "from app.ai.rag import RetrievalIndex; "
            "RetrievalIndex._build_dense = lambda self: False; "
            "import app.main, uvicorn; "
            f'uvicorn.run(app.main.app, host="127.0.0.1", port={port}, log_level="warning")'
        )
        server = subprocess.Popen(
            [sys.executable, "-c", server_code],
            cwd=SERVER,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            wait_health(f"{base}/api/v1/health", server)
            result = subprocess.run(
                ["node", str(BROWSER_CHECK), base],
                cwd=ROOT,
                env=env,
                timeout=90,
                check=False,
            )
            return result.returncode
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())

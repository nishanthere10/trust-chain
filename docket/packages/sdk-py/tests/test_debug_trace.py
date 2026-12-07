import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trustchain_debug import DebugTraceClient


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class PassiveTraceTests(unittest.TestCase):
    def test_metadata_only_redaction_and_auth(self):
        requests = []

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            if request.full_url.endswith("/debug/traces"):
                return FakeResponse({"trace_id": "dt_python"})
            return FakeResponse({"ok": True})

        client = DebugTraceClient(
            base_url="http://localhost:8080/",
            project_id="python-app",
            app_name="sample",
            api_token="operator-token",
            metadata={"api_key": "sk-test-abcdefghijklmnopqrstuvwxyz"},
        )
        trace = client.start_trace()
        trace.record(
            kind="model",
            name="reply",
            input={"prompt": "private"},
            output={"text": "private"},
            attributes={"authorization": "Bearer hidden-secret"},
        )

        with patch("trustchain_debug.client.urllib.request.urlopen", side_effect=fake_urlopen):
            result = trace.finish()

        self.assertEqual(result.trace_id, "dt_python")
        self.assertEqual(result.capture_status, "complete")
        self.assertEqual(len(requests), 3)
        self.assertEqual(requests[0][0].get_header("Authorization"), "Bearer operator-token")
        manifest = json.loads(requests[0][0].data)
        self.assertEqual(manifest["metadata"]["api_key"], "[REDACTED:SECRET]")
        events = json.loads(requests[1][0].data)["events"]
        self.assertNotIn("input", events[0])
        self.assertNotIn("output", events[0])
        self.assertEqual(events[0]["attributes"]["authorization"], "[REDACTED:SECRET]")

    def test_opt_in_records_redacted_content_and_span_preserves_errors(self):
        requests = []

        def fake_urlopen(request, timeout):
            requests.append(request)
            if request.full_url.endswith("/debug/traces"):
                return FakeResponse({"trace_id": "dt_optin"})
            return FakeResponse({"ok": True})

        client = DebugTraceClient(
            base_url="http://localhost:8080",
            project_id="python-app",
            app_name="sample",
            content_mode="opt_in",
        )
        trace = client.start_trace()
        original = RuntimeError("application failed")
        with self.assertRaises(RuntimeError) as raised:
            with trace.span(kind="tool", name="fetch", input={"password": "hidden"}):
                raise original
        self.assertIs(raised.exception, original)

        with patch("trustchain_debug.client.urllib.request.urlopen", side_effect=fake_urlopen):
            result = trace.finish()

        self.assertEqual(result.capture_status, "complete")
        event = json.loads(requests[1].data)["events"][0]
        self.assertEqual(event["status"], "error")
        self.assertEqual(event["input"]["password"], "[REDACTED:SECRET]")
        self.assertEqual(event["error"], "application failed")

    def test_async_span_and_oversized_event_capture_status(self):
        client = DebugTraceClient(
            base_url="http://localhost:8080",
            project_id="python-app",
            app_name="sample",
        )
        trace = client.start_trace()

        async def run_span():
            async with trace.async_span(kind="model", name="async-reply"):
                return "ok"

        self.assertEqual(asyncio.run(run_span()), "ok")
        trace.record(kind="tool", name="large", attributes={"payload": "x" * 5000})
        self.assertEqual(trace.capture_status, "partial")
        self.assertEqual(len(trace._events), 1)

    def test_network_failure_is_fail_open_for_span_and_reported_on_finish(self):
        client = DebugTraceClient(
            base_url="http://localhost:8080",
            project_id="python-app",
            app_name="sample",
        )
        trace = client.start_trace()
        with trace.span(kind="tool", name="value"):
            result = 42
        self.assertEqual(result, 42)

        with patch("trustchain_debug.client.urllib.request.urlopen", side_effect=OSError("offline")):
            result = trace.finish()

        self.assertEqual(result.capture_status, "failed")
        self.assertIn("offline", result.error)


if __name__ == "__main__":
    unittest.main()

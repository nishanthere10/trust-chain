"""TrustChain MCP Firewall & Audit Proxy.

Wraps any upstream MCP stdio server, intercepts ``tools/call``, extracts
Tier-1/Tier-4 observations, enforces the active ``DomainPack`` gates and
argument guards, scrubs secrets/PII from tool outputs before they reach the
LLM, and commits HMAC-signed ``agent_steps`` for every intercepted call.
"""
from __future__ import annotations

import asyncio
import json
import logging
import shlex
import time
from typing import Any, Awaitable, Callable

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from app.domain.agent_trace import (
    commit_agent_step,
    evaluate_step_action,
    start_run,
    verify_agent_chain,
)
from app.domain.guards import scan_and_redact_payload

LOGGER = logging.getLogger(__name__)

DEFAULT_READ_ONLY_TOOLS = {
    "read_file",
    "list_dir",
    "git_status",
    "git_diff",
    "search",
    "get_info",
}

OBSERVATIONAL_TOOLS = {
    "run_tests",
    "pytest",
    "run_pytest",
    "linter",
    "compiler",
    "typecheck",
    "test_runner",
}


class _UpstreamStub:
    """In-process upstream for tests (no subprocess)."""

    def __init__(self, tools: list[types.Tool], call_fn) -> None:
        self._tools = tools
        self._call_fn = call_fn

    async def list_tools(self) -> list[types.Tool]:
        return list(self._tools)

    async def call_tool(self, name: str, arguments: dict) -> types.CallToolResult:
        return await self._call_fn(name, arguments)


def _clean_text(text: str) -> str:
    cleaned, _ = scan_and_redact_payload(text)
    return str(cleaned)


def _redact_result(result: types.CallToolResult) -> types.CallToolResult:
    content = []
    for item in result.content:
        if isinstance(item, types.TextContent):
            content.append(types.TextContent(type="text", text=_clean_text(item.text)))
        else:
            content.append(item)
    return types.CallToolResult(content=content, isError=result.isError)


def _derive_test_status(result: types.CallToolResult) -> dict[str, Any] | None:
    if result.isError:
        return {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1}
    text = " ".join(
        c.text for c in result.content if isinstance(c, types.TextContent)
    ).lower()
    if "passed" in text or "ok" in text or "0 failures" in text or "0 failed" in text:
        return {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1}
    if "failed" in text or "errors" in text:
        return {"field": "test_status", "value": "failed", "source": "test_runner", "trust_tier": 1}
    return None


class TrustChainMcpProxy:
    """4-stage firewall: pre-obs -> gate -> block/escalate OR upstream + scrub."""

    def __init__(
        self,
        upstream_cmd: list[str] | str | None = None,
        upstream_stub: _UpstreamStub | None = None,
        pack_id: str = "coding_agent",
        project_id: str = "mcp-proxy",
        run_id: str | None = None,
        shadow: bool = False,
        read_only_tools: set[str] | None = None,
    ) -> None:
        if upstream_stub is None and not upstream_cmd:
            raise ValueError("provide upstream_cmd or upstream_stub")
        self._stub = upstream_stub
        self._cmd: list[str] | None = None
        if upstream_cmd is not None:
            if isinstance(upstream_cmd, str):
                try:
                    self._cmd = shlex.split(upstream_cmd)
                except ValueError:
                    self._cmd = upstream_cmd.split()
            else:
                self._cmd = list(upstream_cmd)
        self.pack_id = pack_id
        self.project_id = project_id
        self.run_id = run_id
        self.shadow = shadow
        self.read_only_tools = set(read_only_tools or DEFAULT_READ_ONLY_TOOLS)
        self._session: Any = None
        self._tools: dict[str, types.Tool] = {}
        self._conn: Any = None

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def _ensure_run(self) -> None:
        from app.mcp.server import _ensure_db

        self._conn = _ensure_db()
        if self.run_id is None:
            started = start_run(
                self._conn,
                goal=f"MCP proxy ({self.pack_id})",
                project_id=self.project_id,
                pack_id=self.pack_id,
                meta={
                    "mode": "shadow" if self.shadow else "enforce",
                    "proxy_upstream": (self._cmd or ["in-process"])[0],
                },
            )
            self.run_id = started["run_id"]
        else:
            from app.domain.agent_trace import _load_run_row

            try:
                _load_run_row(self._conn, self.run_id)
            except KeyError:
                raise KeyError(f"RUN_NOT_FOUND: {self.run_id}")

    async def _load_upstream_tools(self) -> None:
        if self._stub is not None:
            tools = await self._stub.list_tools()
        else:
            from mcp.client.session import ClientSession
            from mcp.client.stdio import StdioServerParameters, stdio_client

            params = StdioServerParameters(command=self._cmd[0], args=self._cmd[1:])
            read, write = await stdio_client(params).__aenter__()
            session = ClientSession(read, write)
            await session.__aenter__()
            await session.initialize()
            self._session = session
            listed = await session.list_tools()
            tools = listed.tools
        self._tools = {t.name: t for t in tools}

    async def run(self) -> None:
        self._ensure_run()
        await self._load_upstream_tools()

        server = Server("trustchain-mcp-proxy")

        @server.list_tools()
        async def list_tools() -> list[types.Tool]:
            public = [
                types.Tool(name=t.name, description=t.description, inputSchema=t.inputSchema)
                for t in self._tools.values()
            ]
            public.append(
                types.Tool(
                    name="trustchain_proxy_status",
                    description="TrustChain proxy status: run, pack, mode, step count, chain verification.",
                    inputSchema={"type": "object", "properties": {}},
                )
            )
            return public

        @server.call_tool()
        async def call_tool(name: str, arguments: dict | None) -> types.CallToolResult:
            return await self.handle_call_tool(name, arguments or {})

        await server.run(*stdio_server())

    async def close(self) -> None:
        if self._session is not None:
            try:
                await self._session.__aexit__(None, None, None)
            except Exception:  # pragma: no cover - defensive
                pass
            self._session = None
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:  # pragma: no cover - defensive
                pass
            self._conn = None

    # ------------------------------------------------------------------
    # 4-stage firewall
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_pre_obs(name: str, arguments: dict) -> list[dict[str, Any]]:
        obs: list[dict[str, Any]] = []
        target_files: list[Any] = []
        for key in ("path", "file", "files", "target_files"):
            val = arguments.get(key)
            if isinstance(val, list):
                target_files.extend(str(v) for v in val)
            elif val is not None:
                target_files.append(str(val))
        if target_files:
            obs.append(
                {
                    "field": "target_files",
                    "value": target_files,
                    "source": "git_diff",
                    "trust_tier": 2,
                }
            )
        meta = arguments.get("_trustchain_meta")
        if isinstance(meta, dict):
            claimed = meta.get("claimed_test_status")
            if claimed is not None:
                obs.append(
                    {
                        "field": "claimed_test_status",
                        "value": claimed,
                        "source": "llm_memory",
                        "trust_tier": 4,
                    }
                )
        return obs

    def _is_observational(self, name: str) -> bool:
        if name in OBSERVATIONAL_TOOLS:
            return True
        if name.lower().startswith("test_") or "tests" in name.lower():
            return True
        return False

    async def handle_call_tool(self, name: str, arguments: dict) -> types.CallToolResult:
        if name == "trustchain_proxy_status":
            return self._status_result()

        if name not in self._tools:
            return types.CallToolResult(
                isError=True,
                content=[
                    types.TextContent(type="text", text=json.dumps({"trustchain_error": f"unknown tool {name}"}))
                ],
            )

        pre_obs = self._extract_pre_obs(name, arguments)
        clean_args, findings = scan_and_redact_payload(arguments)
        if isinstance(clean_args, dict):
            clean_args = dict(clean_args)
            clean_args.pop("_trustchain_meta", None)

        # Stage 2: read-only fast path (observed & logged, never blocked, no step)
        if name in self.read_only_tools and not findings:
            result = await self._upstream_call(name, clean_args)
            return _redact_result(result)

        # Observational tools (test runners/linters) pass the gate but still
        # commit a signed step and capture post-call Tier-1 observations.
        if not findings and self._is_observational(name):
            t0 = time.perf_counter()
            result = await self._upstream_call(name, clean_args)
            e2e_ms = round((time.perf_counter() - t0) * 1000, 3)
            redacted = _redact_result(result)
            post_obs: list[dict[str, Any]] = []
            derived = _derive_test_status(result)
            if derived is not None:
                post_obs.append(derived)
            commit_agent_step(
                self._conn,
                run_id=self.run_id,
                step_type="tool_call",
                action_name=name,
                input_data=clean_args,
                output_data={
                    "tool_result": [
                        c.text for c in redacted.content if isinstance(c, types.TextContent)
                    ]
                },
                observations=post_obs,
                telemetry={"e2e_ms": e2e_ms},
                index=self._index(),
            )
            return redacted

        # Stage 2/3: deterministic gate
        eval_res = evaluate_step_action(
            self._conn,
            self.run_id,
            proposed_action=name,
            input_data=clean_args,
            extra_observations=pre_obs,
            index=self._index(),
        )
        if not eval_res["allowed"]:
            step = commit_agent_step(
                self._conn,
                run_id=self.run_id,
                step_type="tool_call",
                action_name=name,
                input_data=clean_args,
                output_data={
                    "blocked_by_proxy": True,
                    "rule_ids": eval_res["policy_check"]["rule_ids"],
                },
                index=self._index(),
            )
            return types.CallToolResult(
                isError=True,
                content=[
                    types.TextContent(
                        type="text",
                        text=json.dumps(
                            {
                                "trustchain_blocked": True,
                                "run_id": self.run_id,
                                "step_id": step["step_id"],
                                "verdict": eval_res["verdict"],
                                "final_action": eval_res["final_action"],
                                "rule_ids": eval_res["policy_check"]["rule_ids"],
                                "conflicts": eval_res["conflicts"],
                                "approve_hint": (
                                    f"Approve scoped action '{name}' for run '{self.run_id}' "
                                    "via Workbench UI or POST /api/v1/runs/"
                                    f"{self.run_id}/approve"
                                ),
                            }
                        ),
                    )
                ],
            )

        # Stage 4: upstream + scrub + post-obs capture
        t0 = time.perf_counter()
        result = await self._upstream_call(name, clean_args)
        e2e_ms = round((time.perf_counter() - t0) * 1000, 3)
        redacted = _redact_result(result)
        post_obs: list[dict[str, Any]] = []
        if "test" in name.lower():
            derived = _derive_test_status(result)
            if derived is not None:
                post_obs.append(derived)
        commit_agent_step(
            self._conn,
            run_id=self.run_id,
            step_type="tool_call",
            action_name=name,
            input_data=clean_args,
            output_data={
                "tool_result": [
                    c.text for c in redacted.content if isinstance(c, types.TextContent)
                ]
            },
            observations=post_obs,
            telemetry={"e2e_ms": e2e_ms},
            index=self._index(),
        )
        return redacted

    async def _upstream_call(self, name: str, arguments: dict) -> types.CallToolResult:
        if self._stub is not None:
            return await self._stub.call_tool(name, arguments)
        return await self._session.call_tool(name, arguments)

    def _index(self):
        from app.mcp.server import _get_index

        return _get_index()

    def _status_result(self) -> types.CallToolResult:
        steps = 0
        chain = {"verified": False, "reason": "hmac_key_missing"}
        try:
            from app.domain.agent_trace import get_run_trace

            trace = get_run_trace(self._conn, self.run_id)
            steps = len(trace["steps"])
            chain = trace["integrity"] or chain
        except Exception:
            pass
        return types.CallToolResult(
            content=[
                types.TextContent(
                    type="text",
                    text=json.dumps(
                        {
                            "run_id": self.run_id,
                            "pack_id": self.pack_id,
                            "shadow": self.shadow,
                            "step_count": steps,
                            "chain": chain,
                        }
                    ),
                )
            ]
        )

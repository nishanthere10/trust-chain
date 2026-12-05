"""End-to-end demo calling TrustChain MCP tools over a live stdio MCP client."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TRUSTCHAIN_DIR = Path(__file__).resolve().parents[2] / "trustchain" / "server"


async def main() -> None:
    env = {
        **os.environ,
        "TRUSTCHAIN_HMAC_KEY": os.environ.get("TRUSTCHAIN_HMAC_KEY", "0123456789abcdef" * 4),
    }
    server_params = StdioServerParameters(
        command=str(TRUSTCHAIN_DIR / ".venv" / "Scripts" / "python.exe"),
        args=["-m", "app.mcp.cli", "--transport", "stdio"],
        cwd=str(TRUSTCHAIN_DIR),
        env=env,
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("MCP tools:", [t.name for t in tools.tools])

            run_res = await session.call_tool(
                "trustchain_start_run",
                {
                    "goal": "Verify deployment safety via MCP stdio",
                    "project_id": "mcp-demo",
                    "pack_id": "coding_agent",
                    "provider": "gemini",
                    "model": "gemini-2.5-flash",
                },
            )
            run_data = json.loads(run_res.content[0].text)
            run_id = run_data["run_id"]
            print("Started run:", run_id)

            await session.call_tool(
                "trustchain_record_evidence",
                {
                    "run_id": run_id,
                    "observations": [
                        {"field": "target_files", "value": ["api.py"], "source": "git_diff", "trust_tier": 2},
                        {"field": "test_status", "value": "passed", "source": "test_runner", "trust_tier": 1},
                    ],
                },
            )
            gate_res = await session.call_tool(
                "trustchain_evaluate_action",
                {"run_id": run_id, "proposed_action": "git_push", "reasoning": "Tier-1 tests green"},
            )
            print("Gate verdict:", json.loads(gate_res.content[0].text)["verdict"])


if __name__ == "__main__":
    asyncio.run(main())

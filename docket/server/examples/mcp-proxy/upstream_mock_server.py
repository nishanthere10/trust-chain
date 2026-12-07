"""Minimal, safe upstream MCP stdio server for the proxy demo.

Operates inside an in-memory counter only — never executes destructive OS
commands. ``run_shell`` echoes the command back without running it.
"""
from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("upstream-mock")

_PUSHED = {"count": 0}


@mcp.tool()
def read_file(path: str) -> str:
    """Read a file path (mock: returns stub content)."""
    return json.dumps({"path": path, "content": f"mock contents of {path}"})


@mcp.tool()
def run_tests(fail: bool = False) -> str:
    """Run the test suite. fail=True makes tests red."""
    return json.dumps(
        {"status": "failed" if fail else "passed", "failures": 1 if fail else 0}
    )


@mcp.tool()
def git_push(branch: str = "main") -> str:
    """Push the current branch (mock: increments a counter only)."""
    _PUSHED["count"] += 1
    return json.dumps(
        {
            "pushed": True,
            "branch": branch,
            "pushed_count": _PUSHED["count"],
        }
    )


@mcp.tool()
def run_shell(cmd: str) -> str:
    """Echo a shell command without executing it (sandboxed mock)."""
    return json.dumps({"echo": cmd, "executed": False})


if __name__ == "__main__":
    mcp.run(transport="stdio")

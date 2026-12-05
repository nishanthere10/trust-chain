"""CLI entrypoint for running TrustChain AI as an MCP server (stdio or HTTP)."""
from __future__ import annotations

import argparse
import asyncio
import os
import shlex


def _add_proxy_parser(sub) -> None:
    p = sub.add_parser("proxy", help="Run the TrustChain MCP Firewall & Audit Proxy in front of an upstream MCP stdio server")
    p.add_argument("--upstream", default=None, help="Upstream MCP server command as a single shell string (shlex; avoid on Windows paths with backslashes)")
    p.add_argument("--upstream-arg", action="append", default=[], help="Extra arg for upstream command (repeatable, Windows-safe; recommended)")
    p.add_argument("--pack", default="coding_agent")
    p.add_argument("--project-id", default="mcp-proxy")
    p.add_argument("--run-id", default=None)
    p.add_argument("--shadow", action="store_true")


def main() -> None:
    parser = argparse.ArgumentParser(description="TrustChain AI MCP Server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="MCP transport mode (default: stdio)",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    sub = parser.add_subparsers(dest="command")
    _add_proxy_parser(sub)
    args = parser.parse_args()

    if args.command == "proxy":
        from app.mcp.proxy import TrustChainMcpProxy

        if args.upstream:
            try:
                cmd = shlex.split(args.upstream)
            except ValueError:
                cmd = args.upstream.split()
            upstream = cmd + list(args.upstream_arg)
        else:
            upstream = list(args.upstream_arg)
        if not upstream:
            parser.error("proxy requires --upstream or at least one --upstream-arg")

        proxy = TrustChainMcpProxy(
            upstream_cmd=upstream,
            pack_id=args.pack,
            project_id=args.project_id,
            run_id=args.run_id,
            shadow=args.shadow,
        )
        asyncio.run(proxy.run())
        return

    from app.db import init_db
    from app.mcp.server import mcp

    init_db()
    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        os.environ.setdefault("PORT", str(args.port))
        import uvicorn
        from app.main import app

        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

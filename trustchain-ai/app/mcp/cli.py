"""CLI entrypoint for running TrustChain AI as an MCP server (stdio or HTTP)."""
from __future__ import annotations

import argparse
import os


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
    args = parser.parse_args()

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

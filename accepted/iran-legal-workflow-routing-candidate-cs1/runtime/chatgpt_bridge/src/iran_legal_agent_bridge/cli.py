"""CLI for local MCP transports."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from iran_legal_agent.service import LegalAgentService

from .protocol import MCPBridge
from .server import serve_http, serve_stdio


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="iran-legal-agent-mcp")
    root.add_argument("--runtime-root", type=Path, default=None)
    root.add_argument("--data-root", type=Path, default=None)
    modes = root.add_subparsers(dest="transport", required=True)
    modes.add_parser("stdio")
    http = modes.add_parser("http")
    http.add_argument("--host", default="127.0.0.1")
    http.add_argument("--port", type=int, default=8770)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    service = LegalAgentService.from_env(args.runtime_root, args.data_root)
    bridge = MCPBridge(service)
    if args.transport == "stdio":
        serve_stdio(bridge)
    else:
        token = os.getenv("IRAN_LEGAL_MCP_TOKEN") or None
        configured = {origin.strip() for origin in os.getenv("IRAN_LEGAL_MCP_ALLOWED_ORIGINS", "").split(",") if origin.strip()}
        allowed = configured or {"http://localhost", "http://127.0.0.1"}
        serve_http(bridge, args.host, args.port, bearer_token=token, allowed_origins=allowed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

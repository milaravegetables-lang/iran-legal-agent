"""MCP stdio and JSON-response Streamable HTTP transports."""
from __future__ import annotations

import hmac
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, TextIO

from .protocol import MCPBridge, PROTOCOL_VERSION, SUPPORTED_PROTOCOL_VERSIONS


MAX_MCP_BODY = 17_000_000


def serve_stdio(bridge: MCPBridge, input_stream: TextIO = sys.stdin, output_stream: TextIO = sys.stdout) -> None:
    for line in input_stream:
        if len(line) > MAX_MCP_BODY:
            response = bridge._error(None, -32700, "Parse error")
        else:
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                response = bridge._error(None, -32700, "Parse error")
            else:
                response = bridge.dispatch(message)
        if response is not None:
            output_stream.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            output_stream.flush()


def build_http_handler(
    bridge: MCPBridge,
    *,
    bearer_token: str | None,
    allowed_origins: set[str],
):  # type: ignore[no-untyped-def]
    class MCPHTTPHandler(BaseHTTPRequestHandler):
        server_version = "IranLegalAgentMCP/0.1.0-rc1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _json(self, status: int, value: dict[str, Any] | None) -> None:
            data = b"" if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            if value is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _security(self) -> bool:
            origin = self.headers.get("Origin")
            if origin is not None and origin not in allowed_origins:
                self._json(HTTPStatus.FORBIDDEN, bridge._error(None, -32000, "Origin denied"))
                return False
            if bearer_token:
                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied.encode("utf-8"), ("Bearer " + bearer_token).encode("utf-8")):
                    self._json(HTTPStatus.UNAUTHORIZED, bridge._error(None, -32001, "Authentication failed"))
                    return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if self.path != "/mcp":
                self._json(HTTPStatus.NOT_FOUND, bridge._error(None, -32601, "Route not found"))
                return
            if not self._security():
                return
            self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
            self.send_header("Allow", "POST")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/mcp":
                self._json(HTTPStatus.NOT_FOUND, bridge._error(None, -32601, "Route not found"))
                return
            if not self._security():
                return
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            accept = self.headers.get("Accept", "")
            if content_type != "application/json" or "application/json" not in accept or "text/event-stream" not in accept:
                self._json(HTTPStatus.BAD_REQUEST, bridge._error(None, -32600, "MCP content negotiation failed"))
                return
            version = self.headers.get("MCP-Protocol-Version")
            if version is not None and version not in SUPPORTED_PROTOCOL_VERSIONS:
                self._json(HTTPStatus.BAD_REQUEST, bridge._error(None, -32600, "Unsupported MCP protocol version"))
                return
            try:
                length = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_MCP_BODY:
                self._json(HTTPStatus.BAD_REQUEST, bridge._error(None, -32600, "Invalid request length"))
                return
            try:
                message = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._json(HTTPStatus.BAD_REQUEST, bridge._error(None, -32700, "Parse error"))
                return
            if not isinstance(message, dict):
                self._json(HTTPStatus.BAD_REQUEST, bridge._error(None, -32600, "Invalid Request"))
                return
            response = bridge.dispatch(message)
            if response is None:
                self._json(HTTPStatus.ACCEPTED, None)
            else:
                self._json(HTTPStatus.OK, response)

    return MCPHTTPHandler


def serve_http(
    bridge: MCPBridge,
    host: str,
    port: int,
    *,
    bearer_token: str | None,
    allowed_origins: set[str],
) -> None:
    if host not in {"127.0.0.1", "localhost", "::1"} and not bearer_token:
        raise ValueError("non-loopback MCP bind requires a bearer token")
    server = ThreadingHTTPServer((host, port), build_http_handler(bridge, bearer_token=bearer_token, allowed_origins=allowed_origins))
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from iran_legal_agent_bridge.protocol import MCPBridge
from iran_legal_agent_bridge.server import build_http_handler

from tests.support import RuntimeTestCase


class BridgeIntegrationTests(RuntimeTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.bridge = MCPBridge(self.service)

    def test_initialize_and_tool_list(self) -> None:
        initialized = self.bridge.dispatch({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}})
        self.assertEqual(initialized["result"]["protocolVersion"], "2025-11-25")
        listed = self.bridge.dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        self.assertEqual(len(listed["result"]["tools"]), 7)
        self.assertTrue(all(not item["annotations"]["destructiveHint"] for item in listed["result"]["tools"]))

    def test_bridge_case_status_contract(self) -> None:
        created = self.bridge.dispatch({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "legal_agent_create_case", "arguments": {"title": "Bridge case", "request_id": "bridge-case-0001"}}})
        self.assertFalse(created["result"]["isError"])
        case_id = created["result"]["structuredContent"]["case_id"]
        status = self.bridge.dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "legal_agent_get_status", "arguments": {"case_id": case_id}}})
        self.assertFalse(status["result"]["isError"])
        self.assertEqual(status["result"]["structuredContent"]["case"]["case_id"], case_id)

    def test_bridge_rejects_extra_database_primitive(self) -> None:
        result = self.bridge.dispatch({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "legal_agent_get_case", "arguments": {"case_id": "case_fake0000", "sql": "SELECT *"}}})
        self.assertTrue(result["result"]["isError"])
        self.assertEqual(result["result"]["structuredContent"]["error"]["code"], "TOOL_SCHEMA_INVALID")

    def test_unknown_mcp_method_fails(self) -> None:
        result = self.bridge.dispatch({"jsonrpc": "2.0", "id": 1, "method": "database/query", "params": {}})
        self.assertEqual(result["error"]["code"], -32601)

    def test_streamable_http_json_round_trip_and_origin(self) -> None:
        handler = build_http_handler(self.bridge, bearer_token="secret", allowed_origins={"http://localhost"})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_address[1]}/mcp"
            payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                    "MCP-Protocol-Version": "2025-11-25",
                    "Origin": "http://localhost",
                    "Authorization": "Bearer secret",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                value = json.load(response)
            self.assertEqual(len(value["result"]["tools"]), 7)
            denied = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Origin": "http://evil.invalid", "Authorization": "Bearer secret"}, method="POST")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(denied, timeout=3)
            self.assertEqual(caught.exception.code, 403)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_get_mcp_returns_405_without_sse_stream(self) -> None:
        handler = build_http_handler(self.bridge, bearer_token=None, allowed_origins={"http://localhost"})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}/mcp", headers={"Origin": "http://localhost"})
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(caught.exception.code, 405)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

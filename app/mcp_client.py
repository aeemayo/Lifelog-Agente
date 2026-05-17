import json
from itertools import count

import requests


class McpError(Exception):
    pass


class McpHttpClient:
    def __init__(self, url, authorization="", timeout=20):
        self.url = url
        self.authorization = authorization
        self.timeout = timeout
        self.session_id = None
        self._ids = count(1)
        self._initialized = False

    def list_tools(self):
        self._ensure_initialized()
        result = self._request("tools/list", {})
        return result.get("tools", [])

    def call_tool(self, name, arguments):
        self._ensure_initialized()
        return self._request("tools/call", {"name": name, "arguments": arguments})

    def _ensure_initialized(self):
        if self._initialized:
            return

        self._request(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {
                    "name": "lifelog-agent",
                    "version": "1.0.0",
                },
            },
        )
        self._notify("notifications/initialized", {})
        self._initialized = True

    def _request(self, method, params):
        payload = {
            "jsonrpc": "2.0",
            "id": next(self._ids),
            "method": method,
            "params": params,
        }
        data = self._post(payload)
        if "error" in data:
            message = data["error"].get("message", "MCP request failed")
            raise McpError(message)
        return data.get("result", {})

    def _notify(self, method, params):
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        }
        self._post(payload, expect_response=False)

    def _post(self, payload, expect_response=True):
        response = requests.post(
            self.url,
            json=payload,
            headers=self._headers(),
            timeout=self.timeout,
        )
        response.raise_for_status()
        if response.headers.get("mcp-session-id"):
            self.session_id = response.headers["mcp-session-id"]

        if not expect_response or not response.content:
            return {}

        content_type = response.headers.get("content-type", "")
        if "text/event-stream" in content_type:
            return self._parse_sse(response.text)
        return response.json()

    def _headers(self):
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self.authorization:
            headers["authorization"] = self.authorization
        if self.session_id:
            headers["mcp-session-id"] = self.session_id
        return headers

    def _parse_sse(self, text):
        data_lines = []
        for line in text.splitlines():
            if line.startswith("data:"):
                data_lines.append(line.removeprefix("data:").strip())
        if not data_lines:
            return {}
        return json.loads("\n".join(data_lines))

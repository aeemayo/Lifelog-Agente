from datetime import datetime, timedelta
import json
from pathlib import Path

from app.config import (
    MONGODB_DB_NAME,
    MONGODB_MCP_AUTHORIZATION,
    MONGODB_MCP_TIMEOUT_SECONDS,
    MONGODB_MCP_URL,
)
from app.mcp_client import McpError, McpHttpClient


class MongoMcpUnavailable(Exception):
    pass


def get_mongodb_mcp():
    url, authorization = _runtime_config()
    if not url:
        raise MongoMcpUnavailable("MONGODB_MCP_URL is not configured.")
    return MongoLifelogMcp(
        McpHttpClient(
            url,
            authorization=authorization,
            timeout=MONGODB_MCP_TIMEOUT_SECONDS,
        )
    )


def _runtime_config():
    if MONGODB_MCP_URL:
        return MONGODB_MCP_URL, MONGODB_MCP_AUTHORIZATION

    config_path = Path(".vscode/mcp.json")
    if not config_path.exists():
        return "", ""

    try:
        data = json.loads(config_path.read_text())
    except (OSError, json.JSONDecodeError):
        return "", ""

    servers = data.get("mcpServers") or data.get("servers") or {}
    server = servers.get("MongoDB MCP Server") or servers.get("mongodb")
    if not isinstance(server, dict):
        return "", ""

    headers = server.get("headers") or {}
    return server.get("url", ""), headers.get("authorization", "")


class MongoLifelogMcp:
    def __init__(self, client):
        self.client = client
        self._tool_names = None

    def health(self):
        return {
            "configured": True,
            "tools": [tool.get("name") for tool in self._tools()],
        }

    def insert_log(self, user_id, log_data):
        document = dict(log_data)
        document["user_id"] = user_id
        document.setdefault("created_at", datetime.utcnow().isoformat())

        available = self._tool_name_set()
        if "insert-one" in available:
            return self.client.call_tool(
                "insert-one",
                {
                    "database": MONGODB_DB_NAME,
                    "collection": "logs",
                    "document": document,
                },
            )

        if "insert-many" in available:
            return self.client.call_tool(
                "insert-many",
                {
                    "database": MONGODB_DB_NAME,
                    "collection": "logs",
                    "documents": [document],
                },
            )

        return self._call_first(
            ("insertOne", "insert_many", "mongodb_insert_many"),
            {
                "database": MONGODB_DB_NAME,
                "collection": "logs",
                "documents": [document],
            },
        )

    def recent_logs(self, user_id, days=7, limit=10):
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self._call_first(
            ("find", "mongodb_find"),
            {
                "database": MONGODB_DB_NAME,
                "collection": "logs",
                "filter": {
                    "user_id": user_id,
                    "$or": [
                        {"created_at": {"$gte": cutoff.isoformat()}},
                        {"created_at": {"$gte": {"$date": cutoff.isoformat()}}},
                    ],
                },
                "sort": {"created_at": -1},
                "limit": limit,
            },
        )

    def weekly_stats(self, user_id, days=7):
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self._call_first(
            ("aggregate", "mongodb_aggregate"),
            {
                "database": MONGODB_DB_NAME,
                "collection": "logs",
                "pipeline": [
                    {
                        "$match": {
                            "user_id": user_id,
                            "$or": [
                                {"created_at": {"$gte": cutoff.isoformat()}},
                                {"created_at": {"$gte": {"$date": cutoff.isoformat()}}},
                            ],
                        }
                    },
                    {
                        "$group": {
                            "_id": None,
                            "avg_sleep": {"$avg": "$sleep_hours"},
                            "avg_energy": {"$avg": "$energy"},
                            "exercise_days": {
                                "$sum": {
                                    "$cond": [
                                        {"$eq": ["$exercise", True]},
                                        1,
                                        0,
                                    ]
                                }
                            },
                            "moods": {"$push": "$mood"},
                        }
                    },
                ],
            },
        )

    def _call_first(self, names, arguments):
        available = self._tool_name_set()
        for name in names:
            if name in available:
                return self.client.call_tool(name, arguments)
        raise McpError(f"None of these MongoDB MCP tools are available: {', '.join(names)}")

    def _tool_name_set(self):
        if self._tool_names is None:
            self._tool_names = {tool.get("name") for tool in self._tools()}
        return self._tool_names

    def _tools(self):
        return self.client.list_tools()


def extract_mcp_text(result):
    content = result.get("content", [])
    parts = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            parts.append(item.get("text", ""))
    return "\n".join(part for part in parts if part).strip()

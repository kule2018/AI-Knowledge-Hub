from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.db.models import McpServer, McpTool
from app.services.llm import get_llm


class McpClient:
    """轻量 MCP 客户端：通过 JSON-RPC 2.0 与服务器交互，演示模式可用内置工具。"""

    def __init__(self, server: McpServer) -> None:
        self.server = server
        self.url = server.url.rstrip("/")
        token = decrypt_secret(server.auth_token_encrypted) if server.auth_token_encrypted else ""
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self._request_id = 0

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def _rpc(self, method: str, params: dict[str, Any] | None = None) -> dict:
        payload = {"jsonrpc": "2.0", "id": self._next_id(), "method": method}
        if params is not None:
            payload["params"] = params
        response = httpx.post(self.url, json=payload, headers=self.headers, timeout=30)
        response.raise_for_status()
        text = response.text.strip()
        if text.startswith("event:") or "\ndata:" in text:
            for line in text.splitlines():
                if line.startswith("data:"):
                    text = line[5:].strip()
                    break
        data = response.json() if text else {}
        if isinstance(data, dict) and "error" in data:
            raise RuntimeError(str(data["error"]))
        return data

    def initialize(self) -> dict:
        result = self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "knowledge-hub", "version": "1.0.0"},
        })
        # 通知服务器初始化完成
        try:
            httpx.post(
                self.url,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                headers=self.headers,
                timeout=10,
            )
        except Exception:
            pass
        return result.get("result", result)

    def list_tools(self) -> list[dict]:
        result = self._rpc("tools/list", {})
        return result.get("result", {}).get("tools", result.get("tools", []))

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        result = self._rpc("tools/call", {"name": name, "arguments": arguments})
        return result.get("result", result)


def sync_server_tools(db: Session, server: McpServer) -> int:
    client = McpClient(server)
    try:
        client.initialize()
        tools = client.list_tools()
    except Exception as exc:
        server.status = "error"
        server.error = str(exc)[:300]
        db.commit()
        raise
    existing = {t.name: t for t in db.query(McpTool).filter(McpTool.server_id == server.id).all()}
    count = 0
    for item in tools:
        name = item.get("name")
        if not name:
            continue
        row = existing.get(name)
        if not row:
            row = McpTool(server_id=server.id, name=name)
            db.add(row)
        row.description = item.get("description", "")
        row.input_schema = item.get("inputSchema", {})
        count += 1
    server.status = "connected"
    server.error = ""
    from datetime import datetime
    server.last_sync_at = datetime.utcnow()
    db.commit()
    return count


def call_mcp_tool(db: Session, workspace_id: int, tool_name: str, arguments: dict[str, Any]) -> Any:
    tools = (
        db.query(McpTool, McpServer)
        .join(McpServer, McpTool.server_id == McpServer.id)
        .filter(
            McpTool.name == tool_name,
            McpTool.enabled.is_(True),
            McpServer.workspace_id == workspace_id,
            McpServer.enabled.is_(True),
            McpServer.status == "connected",
        )
        .all()
    )
    if not tools:
        return {"error": f"未找到可用的 MCP 工具：{tool_name}"}
    tool, server = tools[0]
    try:
        return McpClient(server).call_tool(tool.name, arguments)
    except Exception as exc:
        return {"error": str(exc)}


def describe_mcp_tools(db: Session, workspace_id: int) -> list[dict]:
    rows = (
        db.query(McpTool, McpServer)
        .join(McpServer, McpTool.server_id == McpServer.id)
        .filter(
            McpServer.workspace_id == workspace_id,
            McpServer.enabled.is_(True),
            McpServer.status == "connected",
            McpTool.enabled.is_(True),
        )
        .all()
    )
    return [
        {
            "name": f"mcp_{tool.name}", "source": "mcp", "server": server.name,
            "description": tool.description, "parameters": tool.input_schema,
            "requires_approval": False,
        }
        for tool, server in rows
    ]


def smart_fallback(question: str, tool_description: str) -> str:
    """未连接外部模型时，基于工具描述给出可解释的降级说明。"""
    return get_llm().chat([
        {
            "role": "system",
            "content": f"工具描述：{tool_description}\n请说明该工具适用场景，不要声称已执行。",
        },
        {"role": "user", "content": question},
    ])

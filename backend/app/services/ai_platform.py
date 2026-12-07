import re
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.db.models import AiModelConfig, FunctionTool, PromptTemplate, User
from app.services.llm import DemoLLM


class DynamicLLM:
    """根据数据库中的模型配置动态调用，兼容 OpenAI / Anthropic 协议。"""

    def __init__(self, config: AiModelConfig) -> None:
        self.config = config
        self.provider = config.provider.lower()
        api_key = decrypt_secret(config.api_key_encrypted) if config.api_key_encrypted else ""
        self.base = (config.base_url or "").rstrip("/")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}" if api_key else "",
        }
        self.api_key = api_key

    def chat(self, messages: list[dict], temperature: float | None = None) -> str:
        if not self.api_key:
            return DemoLLM().chat(messages)
        if self.provider in ("anthropic", "claude"):
            return self._anthropic(messages)
        return self._openai(messages, temperature)

    def _openai(self, messages: list[dict], temperature: float | None) -> str:
        response = httpx.post(
            f"{self.base}/chat/completions",
            json={
                "model": self.config.model,
                "messages": messages,
                "temperature": temperature if temperature is not None else self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "stream": False,
            },
            headers=self.headers,
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    def _anthropic(self, messages: list[dict]) -> str:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        chat_messages = [m for m in messages if m["role"] != "system"]
        response = httpx.post(
            f"{self.base}/messages",
            json={
                "model": self.config.model or "claude-3-5-sonnet-latest",
                "max_tokens": self.config.max_tokens,
                "system": system,
                "messages": chat_messages,
            },
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            timeout=120,
        )
        response.raise_for_status()
        return "".join(block.get("text", "") for block in response.json().get("content", []))


def resolve_model(db: Session, workspace_id: int | None, purpose: str = "chat",
                  model_id: int | None = None) -> DynamicLLM | None:
    query = db.query(AiModelConfig).filter(AiModelConfig.enabled.is_(True))
    if model_id:
        row = query.filter(AiModelConfig.id == model_id).first()
    else:
        scope = query.filter(
            (AiModelConfig.workspace_id == workspace_id) | (AiModelConfig.workspace_id.is_(None))
        ).filter(AiModelConfig.purpose == purpose)
        row = scope.filter(AiModelConfig.is_default.is_(True)).first() or scope.first()
    return DynamicLLM(row) if row else None


def render_prompt(template: PromptTemplate, variables: dict[str, Any]) -> tuple[str, str]:
    def render(text: str) -> str:
        result = text or ""
        for key, value in (variables or {}).items():
            result = result.replace("{{" + key + "}}", str(value))
            result = result.replace("{{ " + key + " }}", str(value))
        return result

    return render(template.system_prompt), render(template.user_prompt)


def invoke_function(tool: FunctionTool, arguments: dict[str, Any]) -> dict[str, Any]:
    if not tool.enabled:
        return {"error": f"工具 {tool.name} 已停用"}
    headers = dict(tool.headers or {})
    try:
        if tool.method.upper() == "GET":
            response = httpx.get(tool.endpoint, params=arguments, headers=headers, timeout=30)
        else:
            response = httpx.request(
                tool.method.upper(), tool.endpoint, json=arguments, headers=headers, timeout=30
            )
        response.raise_for_status()
        try:
            return response.json()
        except Exception:
            return {"text": response.text[:4000]}
    except Exception as exc:
        return {"error": str(exc)}


def builtin_function_tools() -> list[dict]:
    return [
        {
            "name": "knowledge_search", "description": "在企业知识库检索", "source": "builtin",
            "parameters": {"query": "string", "base_id": "integer", "top_k": "integer"},
            "requires_approval": False,
        },
        {
            "name": "wiki_publish", "description": "发布 Wiki 页面", "source": "builtin",
            "parameters": {"page_id": "integer"}, "requires_approval": True,
        },
        {
            "name": "http_fetch", "description": "抓取外部网页", "source": "builtin",
            "parameters": {"url": "string"}, "requires_approval": True,
        },
    ]


def describe_function_tools(db: Session, workspace_id: int | None) -> list[dict]:
    rows = (
        db.query(FunctionTool)
        .filter(
            (FunctionTool.workspace_id == workspace_id) | (FunctionTool.workspace_id.is_(None)),
            FunctionTool.enabled.is_(True),
        )
        .all()
    )
    return [
        {
            "name": row.name, "description": row.description, "source": "function",
            "parameters": row.parameters, "requires_approval": row.requires_approval,
            "endpoint": row.endpoint,
        }
        for row in rows
    ]

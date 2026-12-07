from typing import Any

from pydantic import BaseModel, Field


class ModelIn(BaseModel):
    name: str = Field(min_length=1)
    provider: str = "openai"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    purpose: str = "chat"
    is_default: bool = False
    enabled: bool = True
    max_tokens: int = 2048
    temperature: float = 0.2
    capabilities: list[str] = []
    extra: dict[str, Any] = {}


class ModelTestIn(BaseModel):
    model_id: int | None = None
    purpose: str = "chat"
    message: str = "请回复：连接正常"


class PromptIn(BaseModel):
    key: str = Field(min_length=1)
    name: str = ""
    category: str = "general"
    system_prompt: str = ""
    user_prompt: str = ""
    variables: list[str] = []
    status: str = "draft"
    is_active: bool = False


class PromptRenderIn(BaseModel):
    prompt_id: int | None = None
    key: str = ""
    variables: dict[str, Any] = {}


class FunctionToolIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    source: str = "http"
    endpoint: str = ""
    method: str = "POST"
    headers: dict[str, Any] = {}
    parameters: dict[str, Any] = {}
    requires_approval: bool = False
    enabled: bool = True


class McpServerIn(BaseModel):
    name: str = Field(min_length=1)
    url: str = ""
    transport: str = "http"
    auth_token: str = ""
    enabled: bool = True


class McpCallIn(BaseModel):
    tool: str = Field(min_length=1)
    arguments: dict[str, Any] = {}

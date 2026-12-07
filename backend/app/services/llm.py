import re
from functools import lru_cache

import httpx

from app.core.config import settings


class DemoLLM:
    """无需 API Key 的演示回答器，直接组织检索片段。"""

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.2) -> str:
        question = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), "用户问题"
        )
        context = next(
            (m["content"] for m in messages if m["role"] == "system" and "【资料" in m["content"]),
            "",
        )
        blocks = re.findall(r"【资料(\d+)】\s*(.*?)(?=【资料\d+】|\Z)", context, re.S)
        if not blocks:
            return "当前为演示模式（未配置 LLM API Key），且未检索到可用资料。请在「文档管理」上传文档后重试。"
        lines = [
            f"当前为演示模式（未配置 LLM API Key）。系统基于检索到的 {len(blocks)} 条资料，围绕「{question}」整理如下：",
            "",
        ]
        for index, (_, body) in enumerate(blocks[:3], start=1):
            clean = re.sub(r"\s+", " ", body).strip()
            lines.append(f"**{index}. 要点 {index}**  ")
            lines.append(clean[:220] + ("……" if len(clean) > 220 else ""))
            lines.append("")
        lines.append("提示：配置 DeepSeek / Qwen 兼容的 `LLM_API_KEY` 后，将自动生成完整的归纳式回答。")
        return "\n".join(lines)


class OpenAICompatibleLLM:
    def __init__(self) -> None:
        self.base = settings.LLM_BASE_URL.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.2) -> str:
        try:
            response = httpx.post(
                f"{self.base}/chat/completions",
                json={
                    "model": settings.LLM_MODEL,
                    "messages": messages,
                    "temperature": temperature,
                    "stream": False,
                },
                headers=self.headers,
                timeout=120,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except Exception as exc:
            return f"LLM 调用失败，已降级为演示回答：{exc}\n" + DemoLLM().chat(messages)


@lru_cache
def get_llm():
    if settings.LLM_PROVIDER.lower() in ("deepseek", "qwen", "openai", "api"):
        if not settings.LLM_API_KEY:
            return DemoLLM()
        return OpenAICompatibleLLM()
    return DemoLLM()

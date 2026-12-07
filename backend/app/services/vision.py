import base64
import re
from functools import lru_cache

import httpx

from app.core.config import settings
from app.services.llm import DemoLLM, get_llm


class VisionResult:
    def __init__(self, answer: str, provider: str, model: str, model_used: bool, regions: list[dict] | None = None):
        self.answer = answer
        self.provider = provider
        self.model = model
        self.model_used = model_used
        self.regions = regions or []


def _data_url(data: bytes, mime: str = "image/jpeg") -> str:
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


class OpenAIVisionLLM:
    def __init__(self) -> None:
        self.base = (settings.VISION_BASE_URL or settings.LLM_BASE_URL).rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {settings.VISION_API_KEY or settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }

    def chat(self, question: str, images: list[tuple[bytes, str]], system: str = "", regions: list[dict] | None = None) -> VisionResult:
        content: list[dict] = []
        if system:
            content.append({"type": "text", "text": system})
        if regions:
            text = "OCR 辅助信息：\n" + "\n".join(
                f"- {r.get('text', '')}（置信度 {r.get('confidence', 0):.2f}）" for r in regions[:30]
            )
            content.append({"type": "text", "text": text})
        for data, mime in images:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": _data_url(data, mime),
                    "detail": settings.VISION_DETAIL if settings.VISION_DETAIL in ("low", "high") else "auto",
                },
            })
        content.append({"type": "text", "text": question})
        response = httpx.post(
            f"{self.base}/chat/completions",
            json={
                "model": settings.VISION_MODEL,
                "messages": [{"role": "user", "content": content}],
                "temperature": 0.2,
                "stream": False,
            },
            headers=self.headers,
            timeout=180,
        )
        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"]
        return VisionResult(answer, "openai-compatible", settings.VISION_MODEL, True, regions)


class AnthropicVisionLLM:
    def __init__(self) -> None:
        self.base = settings.VISION_BASE_URL.rstrip("/") or "https://api.anthropic.com/v1"
        self.headers = {
            "x-api-key": settings.VISION_API_KEY,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

    def chat(self, question: str, images: list[tuple[bytes, str]], system: str = "", regions: list[dict] | None = None) -> VisionResult:
        content: list[dict] = []
        if regions:
            text = "OCR 辅助信息：\n" + "\n".join(f"- {r.get('text', '')}" for r in regions[:30])
            content.append({"type": "text", "text": text})
        for data, mime in images:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": mime, "data": base64.b64encode(data).decode("ascii")},
            })
        content.append({"type": "text", "text": question})
        body = {
            "model": settings.VISION_MODEL if "claude" in settings.VISION_MODEL else "claude-3-5-sonnet-latest",
            "max_tokens": 2048,
            "messages": [{"role": "user", "content": content}],
        }
        if system:
            body["system"] = system
        response = httpx.post(f"{self.base}/messages", json=body, headers=self.headers, timeout=180)
        response.raise_for_status()
        answer = "".join(block.get("text", "") for block in response.json().get("content", []))
        return VisionResult(answer, "anthropic", body["model"], True, regions)


class DemoVision:
    def chat(self, question: str, images: list[tuple[bytes, str]], system: str = "", regions: list[dict] | None = None) -> VisionResult:
        if regions:
            text = "\n".join(f"- {r['text']}" for r in regions[:10] if r.get("text"))
            answer = (
                "当前为演示模式（未配置视觉模型 API Key）。已基于 OCR 识别到的图片文字做初步回答：\n\n"
                + (text or "未识别到文字。")
                + f"\n\n你的问题：{question}\n\n配置 VISION_API_KEY / VISION_MODEL 后将启用真正的视觉理解。"
            )
        else:
            answer = (
                "当前为演示模式（未配置视觉模型 API Key），无法进行真正的图像理解。"
                "请配置 VISION_API_KEY 与 VISION_MODEL（如 gpt-4o-mini），或启用 PADDLEOCR 获取 OCR 辅助信息。"
            )
        return VisionResult(answer, "demo", "none", False, regions or [])


@lru_cache
def get_vision():
    provider = settings.VISION_PROVIDER.lower()
    api_key = settings.VISION_API_KEY or settings.LLM_API_KEY
    if provider == "demo" or not api_key:
        return DemoVision()
    if provider == "anthropic" or "claude" in settings.VISION_MODEL.lower():
        return AnthropicVisionLLM()
    if provider in ("auto", "openai", "qwen", "qwen-vl", "gpt-4v"):
        return OpenAIVisionLLM()
    return DemoVision()


def vision_status() -> dict:
    provider = settings.VISION_PROVIDER.lower()
    api_key = settings.VISION_API_KEY or settings.LLM_API_KEY
    if provider == "demo" or not api_key:
        return {"enabled": False, "provider": "demo", "model": "none", "reason": "未配置 VISION_API_KEY"}
    instance = get_vision()
    return {
        "enabled": True,
        "provider": instance.__class__.__name__,
        "model": settings.VISION_MODEL,
        "has_ocr_fallback": settings.PADDLEOCR_ENABLED,
    }

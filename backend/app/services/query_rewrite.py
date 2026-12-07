import json
import re

from app.core.config import settings
from app.services.llm import get_llm

SYNONYMS = {
    "离职": "解除劳动合同",
    "入职": "新员工报到",
    "报销": "费用报销",
    "年假": "年休假",
    "权限": "访问控制 RBAC ACL",
    "上传": "文档接入",
    "检索": "搜索 查询",
}


def rule_rewrite(query: str, count: int) -> list[str]:
    variants = [query]
    expanded = query
    for source, target in SYNONYMS.items():
        if source in expanded:
            expanded = expanded.replace(source, target)
    variants.append(expanded)
    variants.extend(
        [
            f"{query} 是什么",
            f"{query} 如何办理",
            f"{query} 流程 说明",
            f"{query} 注意事项",
        ]
    )
    seen: set[str] = set()
    result: list[str] = []
    for item in variants:
        normalized = re.sub(r"\s+", " ", item).strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
        if len(result) >= count:
            break
    return result


def rewrite(query: str) -> list[str]:
    count = max(1, settings.QUERY_EXPANSIONS)
    if settings.LLM_PROVIDER.lower() == "demo" or not settings.LLM_API_KEY:
        return rule_rewrite(query, count)
    prompt = (
        "你是查询改写器。针对用户问题生成多条用于召回的查询语句。"
        "只返回 JSON 数组，例如 [\"问题原文\", \"同义改写\"]，不要其他内容。\n"
        f"用户问题：{query}"
    )
    try:
        raw = get_llm().chat(
            [
                {"role": "system", "content": "你只输出 JSON 数组。"},
                {"role": "user", "content": prompt},
            ]
        )
        items = json.loads(re.sub(r"```json|```", "", raw).strip())
        if isinstance(items, list) and items:
            return [query] + [str(item) for item in items[: max(0, count - 1)]]
    except Exception:
        pass
    return rule_rewrite(query, count)

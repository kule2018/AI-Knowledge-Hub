import json
import re
import uuid

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import AgentRun, Checkpoint, WikiPage
from app.schemas.agent import AgentRunIn, ToolCreateIn
from app.services.graph import GraphService
from app.services.llm import get_llm
from app.services.retrieval import RetrievalService

BUILTIN_TOOLS = [
    {"name": "knowledge_search", "description": "在企业知识库中执行混合检索", "source": "builtin", "requires_approval": False},
    {"name": "wiki_lookup", "description": "查询 LLM Wiki 知识页面", "source": "builtin", "requires_approval": False},
    {"name": "graph_query", "description": "查询知识图谱实体与关系", "source": "builtin", "requires_approval": False},
    {"name": "wiki_publish", "description": "发布或更新 Wiki 页面（写操作）", "source": "builtin", "requires_approval": True},
    {"name": "http_fetch", "description": "访问外部 URL（写操作需审批）", "source": "builtin", "requires_approval": True},
]


class ToolRegistry:
    def __init__(self) -> None:
        self.external: list[dict] = []

    def list(self, db: Session | None = None, workspace_id: int | None = None) -> list[dict]:
        tools = list(BUILTIN_TOOLS) + list(self.external)
        if db is not None:
            try:
                from app.services.ai_platform import describe_function_tools
                from app.services.mcp import describe_mcp_tools

                tools += describe_function_tools(db, workspace_id)
                tools += describe_mcp_tools(db, workspace_id)
            except Exception:
                pass
        return tools

    def register(self, payload: ToolCreateIn) -> dict:
        tool = {
            "name": payload.name,
            "description": payload.description,
            "endpoint": payload.endpoint,
            "source": "mcp",
            "requires_approval": payload.requires_approval,
        }
        self.external = [item for item in self.external if item["name"] != payload.name]
        self.external.append(tool)
        return {key: value for key, value in tool.items() if key != "endpoint"}

    def invoke(self, name: str, args: dict, db: Session) -> dict:
        if name == "knowledge_search":
            found = RetrievalService(db).search(
                args.get("query", ""), base_id=args.get("base_id"), top_k=args.get("top_k", 5)
            )
            return {"results": found["results"], "pipeline": found["pipeline"]}
        if name == "wiki_lookup":
            keyword = args.get("query", "")
            rows = (
                db.query(WikiPage)
                .filter(WikiPage.title.like(f"%{keyword}%") | WikiPage.content.like(f"%{keyword}%"))
                .limit(5)
                .all()
            )
            return {"pages": [{"id": row.id, "title": row.title, "summary": row.summary} for row in rows]}
        if name == "graph_query":
            return GraphService().query(db, args.get("query", ""), args.get("depth", 1))
        if name == "wiki_publish":
            page = db.query(WikiPage).filter(WikiPage.id == args.get("page_id")).first()
            if not page:
                return {"error": "页面不存在"}
            page.status = "published"
            db.commit()
            return {"page_id": page.id, "status": page.status}
        if name == "http_fetch":
            response = httpx.get(args.get("url", ""), timeout=20)
            return {"status_code": response.status_code, "text": response.text[:2000]}
        for tool in self.external:
            if tool["name"] == name:
                response = httpx.post(tool["endpoint"], json=args, timeout=30)
                return response.json()
        from app.db.models import FunctionTool, McpServer, McpTool
        from app.services.ai_platform import invoke_function
        from app.services.mcp import call_mcp_tool

        dynamic = db.query(FunctionTool).filter(FunctionTool.name == name, FunctionTool.enabled.is_(True)).first()
        if dynamic:
            return invoke_function(dynamic, args)
        joined = (
            db.query(McpTool, McpServer)
            .join(McpServer, McpTool.server_id == McpServer.id)
            .filter(McpTool.name == name, McpTool.enabled.is_(True))
            .first()
        )
        if joined:
            mcp_result = call_mcp_tool(db, joined[1].workspace_id, name, args)
            if "error" not in mcp_result:
                return mcp_result
        return {"error": f"未知工具：{name}"}


tool_registry = ToolRegistry()


class LangGraphRunner:
    """LangGraph 编排：路由 → 专用 Agent → 工具 → 回答，使用内存 Checkpointer。"""

    def __init__(self, registry: ToolRegistry) -> None:
        from langgraph.checkpoint.memory import MemorySaver
        from langgraph.graph import END, StateGraph

        self.registry = registry
        builder = StateGraph(dict)
        builder.add_node("router", self.router)
        builder.add_node("rag_agent", self.rag_agent)
        builder.add_node("wiki_agent", self.wiki_agent)
        builder.add_node("graph_agent", self.graph_agent)
        builder.add_node("tool_agent", self.tool_agent)
        builder.add_node("respond", self.respond)
        builder.set_entry_point("router")
        builder.add_conditional_edges(
            "router",
            lambda state: state["route"],
            {
                "rag": "rag_agent",
                "wiki": "wiki_agent",
                "graph": "graph_agent",
                "tool": "tool_agent",
            },
        )
        for node in ("rag_agent", "wiki_agent", "graph_agent", "tool_agent"):
            builder.add_edge(node, "respond")
        builder.add_edge("respond", END)
        self.app = builder.compile(checkpointer=MemorySaver())

    @staticmethod
    def router(state: dict) -> dict:
        return state

    def rag_agent(self, state: dict) -> dict:
        state["tool_result"] = RetrievalService(state["db"]).query(
            state["message"], base_id=state.get("base_id")
        )
        return state

    def wiki_agent(self, state: dict) -> dict:
        state["tool_result"] = self.registry.invoke(
            "wiki_lookup", {"query": state["message"]}, state["db"]
        )
        return state

    def graph_agent(self, state: dict) -> dict:
        state["tool_result"] = self.registry.invoke(
            "graph_query", {"query": state["message"]}, state["db"]
        )
        return state

    def tool_agent(self, state: dict) -> dict:
        state["tool_result"] = self.registry.invoke(
            state.get("tool", "knowledge_search"), state.get("tool_args", {}), state["db"]
        )
        return state

    @staticmethod
    def respond(state: dict) -> dict:
        payload = json.dumps(state.get("tool_result", {}), ensure_ascii=False)[:6000]
        state["output"] = {
            "answer": get_llm().chat(
                [
                    {
                        "role": "system",
                        "content": "你是企业知识 Agent。基于工具返回结果，给出简洁的中文回答。",
                    },
                    {"role": "user", "content": f"问题：{state['message']}\n工具结果：{payload}"},
                ]
            ),
            "route": state["route"],
            "tool_result": state.get("tool_result", {}),
        }
        return state

    def invoke(self, state: dict) -> dict:
        return self.app.invoke(
            state, config={"configurable": {"thread_id": state["thread_id"]}}
        )


class AgentService:
    def __init__(self) -> None:
        self.registry = tool_registry
        self.graph_runner: LangGraphRunner | None = None
        if settings.LANGGRAPH_ENABLED:
            try:
                self.graph_runner = LangGraphRunner(self.registry)
            except ImportError:
                self.graph_runner = None

    @staticmethod
    def _route(message: str) -> str:
        if re.search(r"发布|删除|导出|调用工具|访问链接", message):
            return "tool"
        if re.search(r"图谱|关系|实体|关联分析", message):
            return "graph"
        if re.search(r"wiki|知识页|生成页面|页面汇总", message, re.I):
            return "wiki"
        return "rag"

    def _plan(self, route: str, message: str, base_id: int | None) -> tuple[str, dict]:
        if route == "graph":
            return "graph_query", {"query": message, "depth": 1}
        if route == "wiki":
            return "wiki_lookup", {"query": message}
        if route == "tool":
            if "发布" in message:
                return "wiki_publish", {"page_id": 1}
            return "http_fetch", {"url": "https://example.com"}
        return "knowledge_search", {"query": message, "base_id": base_id, "top_k": 5}

    @staticmethod
    def _checkpoint(db: Session, thread_id: str, run_id: int, node: str, state: dict) -> None:
        db.add(
            Checkpoint(
                thread_id=thread_id, run_id=run_id, node=node, state=state
            )
        )
        db.flush()

    def _execute(self, db: Session, route: str, tool: str, tool_args: dict, message: str) -> dict:
        state = {
            "db": db,
            "thread_id": f"exec-{uuid.uuid4().hex[:8]}",
            "message": message,
            "route": route,
            "tool": tool,
            "tool_args": tool_args,
            "base_id": tool_args.get("base_id"),
        }
        if self.graph_runner:
            try:
                return self.graph_runner.invoke(state)["output"]
            except Exception:
                pass
        if route == "rag":
            answer = RetrievalService(db).query(message, base_id=tool_args.get("base_id"))
            return {
                "answer": answer["answer"],
                "route": route,
                "sources": answer["sources"],
                "trace_id": answer["trace_id"],
            }
        result = self.registry.invoke(tool, tool_args, db)
        return {
            "answer": get_llm().chat(
                [
                    {"role": "system", "content": "你是企业知识 Agent，基于工具结果用中文简洁回答。"},
                    {"role": "user", "content": f"问题：{message}\n工具结果：{json.dumps(result, ensure_ascii=False)[:4000]}"},
                ]
            ),
            "route": route,
            "tool_result": result,
        }

    def run(self, db: Session, user_id: int | None, payload: AgentRunIn) -> AgentRun:
        thread_id = payload.thread_id or uuid.uuid4().hex[:16]
        run = AgentRun(
            thread_id=thread_id,
            user_id=user_id,
            base_id=payload.base_id,
            status="running",
            message=payload.message,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        route = self._route(payload.message)
        run.route = route
        tool, tool_args = self._plan(route, payload.message, payload.base_id)
        self._checkpoint(db, thread_id, run.id, "router", {"route": route, "tool": tool})

        if payload.hitl and self.registry.list() and any(
            t["name"] == tool and t["requires_approval"] for t in self.registry.list()
        ):
            run.status = "awaiting_approval"
            run.pending = {
                "tool": tool,
                "args": tool_args,
                "preview": f"即将调用工具 {tool}，参数：{json.dumps(tool_args, ensure_ascii=False)}",
            }
            run.output = {"answer": "检测到写操作，已暂停执行，等待人工审批。", "route": route}
            self._checkpoint(db, thread_id, run.id, "hitl", run.pending)
            db.commit()
            db.refresh(run)
            return run

        run.output = self._execute(db, route, tool, tool_args, payload.message)
        run.status = "completed"
        self._checkpoint(db, thread_id, run.id, "respond", {"status": "completed"})
        db.commit()
        db.refresh(run)
        return run

    def approve(self, db: Session, run_id: int, approved: bool, comment: str = "") -> AgentRun:
        run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
        if not run:
            raise ValueError("运行记录不存在")
        if run.status != "awaiting_approval":
            return run
        pending = run.pending or {}
        if approved:
            result = self.registry.invoke(pending.get("tool", ""), pending.get("args", {}), db)
            output = dict(run.output or {})
            output["answer"] = "审批通过，工具已执行。"
            output["tool_result"] = result
            run.output = output
            run.status = "completed"
            self._checkpoint(db, run.thread_id, run.id, "tool_approved", {"comment": comment, "result": result})
        else:
            run.status = "rejected"
            run.output = {"answer": "审批未通过，操作已取消。", "route": run.route}
            self._checkpoint(db, run.thread_id, run.id, "tool_rejected", {"comment": comment})
        run.pending = {}
        db.commit()
        db.refresh(run)
        return run

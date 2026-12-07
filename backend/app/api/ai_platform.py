from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import encrypt_secret
from app.db.models import (
    AiModelConfig, FunctionTool, McpServer, McpTool, PromptTemplate, User,
)
from app.schemas.ai_platform import (
    FunctionToolIn, McpCallIn, McpServerIn, ModelIn, ModelTestIn, PromptIn, PromptRenderIn,
)
from app.services.ai_platform import (
    describe_function_tools, invoke_function, render_prompt, resolve_model,
)
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.mcp import McpClient, call_mcp_tool, sync_server_tools

router = APIRouter(prefix="/ai-platform", tags=["AI 平台配置"])


def _scoped(query, workspace_id: int):
    return query.filter((AiModelConfig.workspace_id == workspace_id) | (AiModelConfig.workspace_id.is_(None)))


# ---------- AI 模型配置 ----------

@router.get("/models")
def models(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    ws = ws_id(user)
    rows = db.query(AiModelConfig).filter(
        (AiModelConfig.workspace_id == ws) | (AiModelConfig.workspace_id.is_(None))
    ).order_by(AiModelConfig.id.desc()).all()
    return [
        {
            "id": r.id, "workspace_id": r.workspace_id, "name": r.name,
            "provider": r.provider, "base_url": r.base_url, "model": r.model,
            "purpose": r.purpose, "is_default": r.is_default, "enabled": r.enabled,
            "max_tokens": r.max_tokens, "temperature": r.temperature,
            "capabilities": r.capabilities or [], "updated_at": r.updated_at,
            "has_key": bool(r.api_key_encrypted),
        }
        for r in rows
    ]


@router.post("/models", status_code=201)
def create_model(payload: ModelIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    data = payload.model_dump(exclude={"api_key"})
    row = AiModelConfig(
        workspace_id=ws_id(user), created_by=user.id,
        api_key_encrypted=encrypt_secret(payload.api_key) if payload.api_key else "",
        **data,
    )
    if row.is_default:
        db.query(AiModelConfig).filter(
            AiModelConfig.workspace_id == ws_id(user), AiModelConfig.purpose == row.purpose
        ).update({"is_default": False}, synchronize_session=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    log(db, "create_ai_model", user.id, "ai_model", str(row.id))
    return {"id": row.id, "name": row.name}


@router.put("/models/{model_id}")
def update_model(model_id: int, payload: ModelIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(AiModelConfig).filter(AiModelConfig.id == model_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    for key, value in payload.model_dump(exclude={"api_key"}).items():
        setattr(row, key, value)
    if payload.api_key:
        row.api_key_encrypted = encrypt_secret(payload.api_key)
    if row.is_default:
        db.query(AiModelConfig).filter(
            AiModelConfig.id != row.id, AiModelConfig.workspace_id == ws_id(user),
            AiModelConfig.purpose == row.purpose,
        ).update({"is_default": False}, synchronize_session=False)
    db.commit()
    return {"message": "模型配置已更新"}


@router.delete("/models/{model_id}")
def delete_model(model_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(AiModelConfig).filter(AiModelConfig.id == model_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    db.delete(row)
    db.commit()
    return {"message": "已删除"}


@router.post("/models/{model_id}/default")
def set_default(model_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(AiModelConfig).filter(AiModelConfig.id == model_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    db.query(AiModelConfig).filter(
        AiModelConfig.workspace_id == ws_id(user), AiModelConfig.purpose == row.purpose
    ).update({"is_default": False}, synchronize_session=False)
    row.is_default = True
    db.commit()
    return {"message": "已设为默认"}


@router.post("/models/test")
def test_model(payload: ModelTestIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    client = resolve_model(db, ws_id(user), payload.purpose, payload.model_id)
    if not client:
        raise HTTPException(status_code=400, detail="未找到可用模型配置")
    answer = client.chat([
        {"role": "system", "content": "你是连通性测试助手。"},
        {"role": "user", "content": payload.message or "请回复：连接正常"},
    ])
    return {
        "answer": answer[:1000],
        "model": client.config.model,
        "provider": client.provider,
        "demo": not client.api_key,
    }


# ---------- Prompt 模板 ----------

@router.get("/prompts")
def prompts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(PromptTemplate).filter(
        (PromptTemplate.workspace_id == ws_id(user)) | (PromptTemplate.workspace_id.is_(None))
    ).order_by(PromptTemplate.id.desc()).all()


@router.post("/prompts", status_code=201)
def create_prompt(payload: PromptIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = PromptTemplate(workspace_id=ws_id(user), created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "key": row.key, "version": row.version}


@router.post("/prompts/{prompt_id}/publish")
def publish_prompt(prompt_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="模板不存在")
    previous = db.query(PromptTemplate).filter(
        PromptTemplate.key == row.key, PromptTemplate.status == "published",
        PromptTemplate.workspace_id == ws_id(user),
    ).all()
    for item in previous:
        item.status = "archived"
        item.is_active = False
    row.status = "published"
    row.is_active = True
    db.commit()
    return {"message": "模板已发布", "version": row.version}


@router.post("/prompts/render")
def render(payload: PromptRenderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = None
    if payload.prompt_id:
        row = db.query(PromptTemplate).filter(PromptTemplate.id == payload.prompt_id).first()
    elif payload.key:
        row = db.query(PromptTemplate).filter(
            PromptTemplate.key == payload.key,
            (PromptTemplate.workspace_id == ws_id(user)) | (PromptTemplate.workspace_id.is_(None)),
        ).filter(PromptTemplate.status == "published").first()
    if not row:
        raise HTTPException(status_code=404, detail="模板不存在或未发布")
    system, user_prompt = render_prompt(row, payload.variables)
    return {"system": system, "user": user_prompt, "key": row.key, "version": row.version}


@router.post("/prompts/{prompt_id}/run")
def run_prompt(prompt_id: int, payload: PromptRenderIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="模板不存在")
    system, user_prompt = render_prompt(row, payload.variables)
    client = resolve_model(db, ws_id(user), "chat")
    if not client:
        raise HTTPException(status_code=400, detail="未配置默认模型")
    answer = client.chat([
        {"role": "system", "content": system},
        {"role": "user", "content": user_prompt},
    ])
    return {"answer": answer, "system": system, "user": user_prompt}


# ---------- Function 工具 ----------

@router.get("/functions")
def functions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(FunctionTool).filter(
        (FunctionTool.workspace_id == ws_id(user)) | (FunctionTool.workspace_id.is_(None))
    ).order_by(FunctionTool.id.desc()).all()
    from app.services.ai_platform import builtin_function_tools
    return builtin_function_tools() + [
        {
            "id": r.id, "name": r.name, "description": r.description, "source": "function",
            "endpoint": r.endpoint, "method": r.method, "parameters": r.parameters or {},
            "requires_approval": r.requires_approval, "enabled": r.enabled,
        }
        for r in rows
    ]


@router.post("/functions", status_code=201)
def create_function(payload: FunctionToolIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = FunctionTool(workspace_id=ws_id(user), created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.post("/functions/{tool_id}/invoke")
def invoke(tool_id: int, arguments: dict, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tool = db.query(FunctionTool).filter(FunctionTool.id == tool_id).first()
    if not tool:
        raise HTTPException(status_code=404, detail="工具不存在")
    return invoke_function(tool, arguments)


@router.delete("/functions/{tool_id}")
def delete_function(tool_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(FunctionTool).filter(FunctionTool.id == tool_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="工具不存在")
    db.delete(row)
    db.commit()
    return {"message": "已删除"}


# ---------- MCP ----------

@router.get("/mcp/servers")
def mcp_servers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(McpServer).filter(McpServer.workspace_id == ws_id(user)).all()
    return [
        {
            "id": r.id, "name": r.name, "url": r.url, "transport": r.transport,
            "status": r.status, "enabled": r.enabled, "last_sync_at": r.last_sync_at,
            "error": r.error, "tools": db.query(McpTool).filter(McpTool.server_id == r.id).count(),
        }
        for r in rows
    ]


@router.post("/mcp/servers", status_code=201)
def create_mcp(payload: McpServerIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    data = payload.model_dump(exclude={"auth_token"})
    row = McpServer(
        workspace_id=ws_id(user), created_by=user.id,
        auth_token_encrypted=encrypt_secret(payload.auth_token) if payload.auth_token else "",
        **data,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.post("/mcp/servers/{server_id}/sync")
def sync_mcp(server_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(McpServer).filter(
        McpServer.id == server_id, McpServer.workspace_id == ws_id(user)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="MCP 服务器不存在")
    try:
        count = sync_server_tools(db, row)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"连接失败：{exc}")
    return {"message": "同步成功", "tools": count, "status": row.status}


@router.get("/mcp/tools")
def mcp_tools(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(McpTool, McpServer)
        .join(McpServer, McpTool.server_id == McpServer.id)
        .filter(McpServer.workspace_id == ws_id(user))
        .all()
    )
    return [
        {
            "id": t.id, "server_id": t.server_id, "name": t.name,
            "description": t.description, "input_schema": t.input_schema, "enabled": t.enabled,
        }
        for t, _ in rows
    ]


@router.post("/mcp/call")
def mcp_call(payload: McpCallIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return call_mcp_tool(db, ws_id(user), payload.tool, payload.arguments)


@router.delete("/mcp/servers/{server_id}")
def delete_mcp(server_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(McpServer).filter(
        McpServer.id == server_id, McpServer.workspace_id == ws_id(user)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="MCP 服务器不存在")
    db.query(McpTool).filter(McpTool.server_id == server_id).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
    return {"message": "已删除"}

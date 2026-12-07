from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import CreationOutput, CreationTemplate, User
from app.schemas.p2 import (
    CreationGenerateIn, CreationOutputOut, CreationTemplateIn, CreationTemplateOut,
)
from app.services.acl import can_access
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.llm import get_llm
from app.services.retrieval import RetrievalService

router = APIRouter(prefix="/creation", tags=["AI 创作工作台"])

CATEGORY_PROMPTS = {
    "faq": "请把资料整理为 8-12 条常见问题与简洁答案，覆盖用户最关心的操作与规则。",
    "training": "请把资料整理为一份新员工培训材料，包含学习目标、分节讲解、要点总结。",
    "quiz": "请基于资料出 10 道题，包含单选题与判断题，并给出答案与解析。",
    "report": "请基于资料生成一份结构化汇报稿，包含背景、现状、问题与建议。",
    "summary": "请对资料做分层摘要，先给一句话结论，再列关键要点与风险提示。",
}


@router.get("/templates", response_model=list[CreationTemplateOut])
def templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(CreationTemplate).filter(
        (CreationTemplate.workspace_id == ws_id(user)) | (CreationTemplate.workspace_id.is_(None))
    ).all()
    return rows


@router.post("/templates", response_model=CreationTemplateOut, status_code=201)
def create_template(
    payload: CreationTemplateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = CreationTemplate(
        workspace_id=ws_id(user), created_by=user.id,
        prompt=payload.prompt or CATEGORY_PROMPTS.get(payload.category, CATEGORY_PROMPTS["summary"]),
        **payload.model_dump(exclude={"prompt"}),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.post("/generate", response_model=CreationOutputOut, status_code=201)
def generate(
    payload: CreationGenerateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    template = db.query(CreationTemplate).filter(CreationTemplate.id == payload.template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="创作模板不存在")
    if payload.base_id and not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    question = payload.topic or template.name
    found = RetrievalService(db).search(question, base_id=payload.base_id, top_k=payload.top_k)
    context = "\n\n".join(
        f"【资料{i}】{item['doc_name']}\n{item['content']}"
        for i, item in enumerate(found["results"], start=1)
    )
    if not context:
        raise HTTPException(status_code=400, detail="未检索到可用资料，请先上传文档")
    messages = [
        {
            "role": "system",
            "content": (
                "你是企业知识创作助手。严格依据资料生成内容，不要编造。"
                "输出使用简体中文 Markdown。\n\n" + template.prompt + "\n\n资料：\n" + context
            ),
        },
        {"role": "user", "content": f"主题：{question}"},
    ]
    content = get_llm().chat(messages)
    doc_ids = sorted({item["doc_id"] for item in found["results"]})
    row = CreationOutput(
        workspace_id=ws_id(user), template_id=template.id,
        title=f"{template.name} · {question[:30]}",
        content=content, base_id=payload.base_id,
        doc_ids=doc_ids, created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log(db, "ai_creation", user.id, "creation_output", str(row.id), {"template": template.name})
    return row


@router.get("/outputs", response_model=list[CreationOutputOut])
def outputs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(CreationOutput)
        .filter(CreationOutput.workspace_id == ws_id(user))
        .order_by(CreationOutput.id.desc())
        .limit(100)
        .all()
    )


@router.delete("/outputs/{output_id}")
def delete_output(
    output_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(CreationOutput).filter(
        CreationOutput.id == output_id, CreationOutput.workspace_id == ws_id(user)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="创作结果不存在")
    db.delete(row)
    db.commit()
    return {"message": "已删除"}

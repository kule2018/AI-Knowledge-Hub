from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import BaseTemplate, Category, KnowledgeBase, Tag, User
from app.schemas.p2 import BaseTemplateApplyIn, BaseTemplateOut
from app.services.audit import log
from app.services.enterprise import ws_id

router = APIRouter(prefix="/base-templates", tags=["知识库模板"])

BUILTIN = [
    {
        "name": "人力资源知识库",
        "category": "HR",
        "description": "入职、考勤、薪酬、绩效、离职全流程制度沉淀",
        "categories": ["入职指引", "考勤休假", "薪酬福利", "绩效考核", "离职交接"],
        "tags": ["员工手册", "制度", "流程"],
        "config": {"welcome": "欢迎使用 HR 知识库", "review_required": True},
    },
    {
        "name": "客服知识库",
        "category": "客服",
        "description": "常见问题、话术、工单处理与升级路径",
        "categories": ["产品FAQ", "标准话术", "投诉处理", "工单流程"],
        "tags": ["FAQ", "话术", "升级"],
        "config": {"welcome": "客服知识库", "top_k": 5},
    },
    {
        "name": "研发知识库",
        "category": "研发",
        "description": "架构设计、接口文档、排障手册与发布规范",
        "categories": ["架构设计", "接口文档", "排障手册", "发布规范"],
        "tags": ["技术", "API", "运维"],
        "config": {"welcome": "研发知识库", "review_required": True},
    },
    {
        "name": "合规知识库",
        "category": "合规",
        "description": "制度条款、审计要求、风险清单与整改记录",
        "categories": ["制度条款", "审计要求", "风险清单", "整改记录"],
        "tags": ["合规", "审计", "风险"],
        "config": {"welcome": "合规知识库", "retention_days": 365},
    },
]


def _seed_templates(db: Session) -> None:
    for item in BUILTIN:
        if db.query(BaseTemplate).filter(BaseTemplate.name == item["name"]).first():
            continue
        db.add(BaseTemplate(**item, is_builtin=True))


@router.get("", response_model=list[BaseTemplateOut])
def templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _seed_templates(db)
    db.commit()
    return db.query(BaseTemplate).order_by(BaseTemplate.id.asc()).all()


@router.post("/apply", status_code=201)
def apply_template(
    payload: BaseTemplateApplyIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    template = db.query(BaseTemplate).filter(BaseTemplate.id == payload.template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    workspace_id = ws_id(user)
    name = payload.name or template.name
    base = KnowledgeBase(
        workspace_id=workspace_id,
        name=name,
        description=template.description,
        acl=[],
        owner_id=user.id,
    )
    db.add(base)
    db.flush()
    for category_name in template.categories or []:
        if not db.query(Category).filter(
            Category.workspace_id == workspace_id, Category.name == category_name
        ).first():
            db.add(Category(workspace_id=workspace_id, name=category_name, description=""))
    for tag_name in template.tags or []:
        if not db.query(Tag).filter(
            Tag.workspace_id == workspace_id, Tag.name == tag_name
        ).first():
            db.add(Tag(workspace_id=workspace_id, name=tag_name, color="#3b82f6"))
    db.commit()
    log(db, "apply_base_template", user.id, "knowledge_base", str(base.id), {"template": template.name})
    return {
        "id": base.id, "name": base.name,
        "categories": len(template.categories or []), "tags": len(template.tags or []),
    }

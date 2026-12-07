from datetime import datetime

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import (
    Category, Department, Document, KnowledgeBase, Tag, User, WikiPage,
    Workspace, WorkspaceMember,
)
from app.services.ingestion import create_document, process_document
from app.services.wiki import WikiService

BASES = [
    ("客户支持知识库", "产品常见问题、账号与工单说明"),
    ("产品技术文档", "RAG 架构、检索流水线与接口说明"),
    ("人事与行政制度", "入职、离职、考勤与休假制度"),
    ("合规与安全", "权限模型、访问控制与审计要求"),
    ("运维手册", "部署、监控与故障处理"),
]

SAMPLES = [
    (
        "客户支持知识库",
        "产品常见问题 FAQ.md",
        """# 产品常见问题 FAQ

## 如何创建知识库
登录控制台后，在左侧知识库区域点击「新建」，输入知识库名称即可创建。创建完成后在「文档管理」页面上传 PDF、DOCX、PPTX、XLSX、TXT 与 Markdown 文件，系统会自动解析、分块并建立索引。

## 文档上传后一直显示排队中怎么办
文档上传后由 Celery Worker 异步执行解析与索引。若长时间处于「解析中」，请检查 Redis 与 Celery Worker 是否正常运行；演示模式使用本地线程池，通常数秒内完成。

## 员工离职需要办理哪些手续
员工离职需要提交离职申请，完成资产归还、权限回收、工作交接与薪资结算四个步骤，最后由人力资源部门确认归档。

## 年假如何计算
员工转正后按司龄计算年休假：满 1 年不满 10 年 5 天，满 10 年不满 20 年 10 天，满 20 年 15 天。当年未休年假可顺延至次年一季度。

## 权限申请与审批流程
权限申请需由直属主管审批，涉及敏感知识库的还需数据安全负责人审批。审批通过后由管理员在权限管理中授予 RBAC 角色与 ACL 范围。
""",
    ),
    (
        "产品技术文档",
        "RAG 技术白皮书.md",
        """# RAG 技术白皮书

## 混合检索 Hybrid Search
系统并行执行 BM25 关键词检索与 BGE-M3 向量检索。BM25 负责精确术语与专有名词召回，向量检索负责语义相近内容召回。

## 加权 RRF
两路召回结果通过倒数排名融合（Reciprocal Rank Fusion）合并，默认 r/k = 60。加权 RRF 可以稳定融合不同量纲的检索分数，避免单一检索器偏差。

## Reranker 精排
融合后的 Top-30 候选交由 BGE Reranker 逐条打分重排。未配置重排模型时系统自动降级为词项重合度重排。

## Query Rewrite
用户问题经 LLM 改写为多条检索查询，默认扩展 3 条，覆盖同义表达与流程化问法，提升召回率。

## Parent-Child 上下文回填
文档按约 500 字切分 child chunk 用于检索，命中后回填约 2400 字的 parent chunk，兼顾检索精度与上下文完整性。

## LLM 生成
最终 Prompt 携带引用编号与来源片段，由 DeepSeek 或 Qwen 模型生成带引用的中文回答。
""",
    ),
    (
        "人事与行政制度",
        "员工手册.md",
        """# 员工手册

## 入职报到
新员工需在入职当天携带身份证件、学历证明与银行卡信息完成报到，领取办公设备并开通企业邮箱、知识库账号与即时通讯账号。

## 考勤规则
标准工作时间为 09:00-18:00，弹性上班窗口为 08:30-10:00。迟到超过 30 分钟需提交说明，月度累计三次将纳入绩效回顾。

## 休假申请
事假与病假需在企业管理系统提交申请，病假超过三天需提供医院证明。年假按司龄计算，需提前两个工作日申请。

## 离职交接
离职流程包括申请提交、资产归还、文档移交、权限回收与薪资结算。所有步骤完成后由 HR 出具离职证明。

## 行为规范
员工不得将未公开的资料上传至外部平台，不得共享个人账号。违反信息安全规定将按公司制度处理。
""",
    ),
    (
        "合规与安全",
        "权限与 ACL 说明.md",
        """# 权限与 ACL 说明

## RBAC 角色模型
系统内置管理员、知识管理员、编辑者与访客四类角色。角色决定用户可以执行的操作，知识库 ACL 决定用户可以看到的资源范围。

## JWT 身份凭证
登录成功后签发 JWT，包含用户邮箱与角色信息。前端在后续请求中通过 Authorization Bearer Header 携带令牌。

## 知识库 ACL
每个知识库可配置可见用户与部门列表。未授权用户在搜索结果中不会看到该知识库的任何片段。

## 审计日志
文档上传、删除、重建索引、Wiki 审核与 Agent 工具审批都会记录审计日志，包含操作人、动作、对象与时间。

## 数据保留
文档版本保留最近 10 个版本，超出后自动清理最早版本。审计日志默认保留 180 天。
""",
    ),
    (
        "运维手册",
        "部署与故障处理.md",
        """# 部署与故障处理

## 本地启动
执行 docker compose up -d 启动 PostgreSQL、Redis、Elasticsearch、MinIO、Neo4j 与 Milvus。后端通过 uvicorn 启动，前端通过 Vite 开发服务器启动。

## 存储与索引
对象存储支持 MinIO 与本地目录；向量检索支持 pgvector、Milvus 与内存索引；关键词检索支持 Elasticsearch 与内置 BM25。

## 任务队列
生产环境启用 Celery，Redis 作为 Broker 与结果后端。演示环境使用本地线程池执行解析与索引任务。

## 常见故障
检索无结果时先确认文档状态是否为已索引；向量召回为空时检查 Embedding 模型是否加载成功；图谱无数据时执行实体关系抽取。

## 监控
LangSmith 可记录 LangGraph Agent 的调用链路。审计日志与 API 健康检查接口可用于日常巡检。
""",
    ),
]


def _get_or_create(db: Session, model, **kwargs):
    from sqlalchemy.exc import IntegrityError

    item = db.query(model).filter_by(**kwargs).first()
    if item:
        return item
    try:
        item = model(**kwargs)
        db.add(item)
        db.flush()
        return item
    except IntegrityError:
        db.rollback()
        return db.query(model).filter_by(**kwargs).first()


def seed_demo(db: Session) -> None:
    workspace = _get_or_create(
        db, Workspace, slug="demo-tenant", name="演示工作空间", plan="enterprise"
    )
    db.commit()

    departments_data = [
        ("产品部", "产品与知识库运营"),
        ("研发部", "平台与算法研发"),
        ("人力资源部", "人事与行政制度"),
        ("客户成功部", "客户支持与工单"),
    ]
    departments = {}
    for name, description in departments_data:
        item = _get_or_create(db, Department, name=name, description=description)
        departments[name] = item

    user = db.query(User).filter(User.email == "demo@knowledge-hub.com").first()
    if not user:
        user = User(
            email="demo@knowledge-hub.com",
            password_hash=hash_password("Knowledge2026"),
            display_name="演示账号",
            role="admin",
            department_id=departments["产品部"].id,
        )
        db.add(user)
        db.flush()
    user.current_workspace_id = workspace.id
    _get_or_create(db, WorkspaceMember, workspace_id=workspace.id, user_id=user.id, role="admin")
    db.commit()

    bases: dict[str, KnowledgeBase] = {}
    for name, description in BASES:
        base = db.query(KnowledgeBase).filter(KnowledgeBase.name == name).first()
        if not base:
            base = KnowledgeBase(name=name, description=description, acl=[], owner_id=user.id)
            db.add(base)
            db.flush()
        bases[name] = base
    db.commit()

    categories = {}
    for name in ("产品支持", "技术文档", "人力资源", "安全合规", "系统运维"):
        categories[name] = _get_or_create(db, Category, name=name).id
    tags = {}
    for name, color in (
        ("常见问题", "#2f7cf6"), ("架构", "#8b5cf6"), ("制度", "#f59e0b"),
        ("安全", "#ef4444"), ("运维", "#22c55e"),
    ):
        tags[name] = _get_or_create(db, Tag, name=name, color=color).id
    db.commit()

    category_map = {
        "客户支持知识库": "产品支持", "产品技术文档": "技术文档",
        "人事与行政制度": "人力资源", "合规与安全": "安全合规", "运维手册": "系统运维",
    }
    tag_map = {
        "客户支持知识库": ["常见问题"], "产品技术文档": ["架构"],
        "人事与行政制度": ["制度"], "合规与安全": ["安全", "制度"], "运维手册": ["运维", "架构"],
    }

    first_doc_id = None
    for base_name, filename, content in SAMPLES:
        base = bases[base_name]
        doc = (
            db.query(Document)
            .filter(Document.base_id == base.id, Document.name == filename)
            .first()
        )
        if not doc:
            doc = create_document(db, base.id, filename, content.encode("utf-8"))
            doc.category_id = categories[category_map[base_name]]
            doc.tags = tag_map[base_name]
            if base_name == "运维手册":
                doc.review_status = "pending"
                doc.status = "pending_review"
                doc.submitted_at = datetime.utcnow()
            db.commit()
            if doc.review_status == "approved":
                process_document(db, doc.id)
        if first_doc_id is None:
            first_doc_id = doc.id

    if first_doc_id and not db.query(WikiPage).filter(WikiPage.doc_id == first_doc_id).first():
        WikiService().generate(db, first_doc_id)

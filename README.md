# 企业级 AI 知识中台
# Knowledge Hub · Advanced RAG + LLM Wiki

企业级 AI 知识中台：文档接入 → 解析分块 → 混合检索 → RRF/Reranker → LLM 问答 → Wiki 自动生成 → 知识图谱 → Agent 运行时。

## 核心模块

| 模块 | 实现 |
| --- | --- |
| Knowledge Management | 知识库/文档 CRUD、版本管理、ACL/RBAC、JWT 鉴权、审计日志、MinIO/本地存储、Celery/线程池任务 |
| RAG Engine | Query Rewrite、BM25 + 向量混合召回、加权 RRF(k=60)、BGE Reranker、Parent-Child 回填、引用式回答 |
| LLM Wiki | 页面自动生成、跨文档关联、草稿/发布审核、增量更新 |
| Knowledge Graph | 实体关系抽取、共现关系、Neo4j 可选同步、邻域查询 |
| Agent Runtime | LangGraph 多 Agent 路由、MCP 工具注册、DB Checkpoint、HITL 人工审批 |
| 业务闭环 | 问答评分反馈 → 自动生成纠错工单 → 工单流转/评论；文档版本归档与回滚；订阅通知 |
| 协同与权限 | 部门/用户管理、角色分配、知识库 ACL（邮箱/角色/部门）、站内消息中心 |
| 运营分析 | 问答日志、平均延迟、热门问题、评分分布、工单与知识覆盖看板 |
| 发布治理 | 文档审核发布工作流、通过后自动索引、待审队列、驳回与通知 |
| 知识组织 | 分类树、标签库、文档打标、带过滤与高亮的全局搜索、收藏夹 |
| 质量保障 | RAG 黄金评测集、Recall@K / MRR / 延迟度量、逐条结果分析 |
| 开放能力 | API 密钥签发/撤销、`X-API-Key` 鉴权、调用示例 |
| 个人中心 | 资料修改、密码修改、通知偏好、我的审计日志 |
| 多租户工作空间 | Workspace/Tenant、成员邀请、空间切换、套餐配额、数据按 `workspace_id` 隔离 |
| 数据源连接器 | Web/Local/S3 实时同步，飞书/企微/钉钉/Confluence/Notion/SharePoint 配置入口，定时增量拉取与同步日志 |
| 企业身份与合规 | SSO（OIDC/SAML/LDAP）、SCIM 用户同步、JIT 自动开户、DLP 敏感词/正则脱敏与拦截 |
| 知识生命周期 | 文档责任人、有效期、过期提醒、自动归档、长期未访问预警 |
| 多级审批流 | 按角色/部门顺序审批、委托与超时升级入口、审批通过后自动发布 |
| 配置中心与 A/B | Prompt/Top-K/Reranker 权重版本化、一键激活回滚、结合评测中心做配置对比 |
| 可观测性与成本 | Prometheus 指标、Token 用量与成本统计、按工作空间/API Key 限流、慢查询追踪 |
| 图谱治理 | 实体 Schema/本体管理、同义实体合并、关系人工审核闭环 |
| Agent 模板 | 模板市场、工具权限范围、Cron 定时运行与运行通知 |
| 生态集成 | Webhook 事件推送与重试、企微/飞书/钉钉/Slack 机器人回调 |
| 导入导出与备份 | JSON 快照导出/下载、环境迁移与灾备恢复 |
| 文档预览与页码引用 | 原件预览、页码/表格/图片片段定位、命中关键词高亮、引用一键回溯原文 |
| 问答会话化 | 多轮对话、历史会话保存/切换/删除、追问带上下文、引用带来源页码 |
| 审核审批打通 | 提交审核自动进入多级审批，逐级流转，末级通过才建索引 |
| 合规策略执行 | 下载限制、文本水印注入、数据保留期到期自动归档并通知 |
| 知识缺口挖掘 | 聚合无命中问答与低分反馈，一键生成补充工单 |
| 反馈→评测闭环 | 低分反馈批量导入评测集，形成线上问题到度量用例的闭环 |
| 知识健康度 | 过期/无责任人/长期未访问/低评分综合打分与风险预警 |
| 表格与图片问答 | 表格结构化保留、OCR 版面坐标、引用标注表格/图片类型 |
| AI 创作工作台 | 基于检索内容生成 FAQ、培训材料、试题、汇报稿、分层摘要 |
| 学习路径 | 岗位/新人学习地图、步骤完成跟踪、从最新文档自动生成 |
| 知识库模板 | HR/客服/研发/合规四类模板，一键建库并初始化分类标签 |
| 浏览器/IDE 插件 | 浏览器控制台脚本（Alt+K 问答）、VS Code manifest 分发 |
| ChatBI | 自然语言查询问答量、满意度、成本与工单数据 |
| 个性化工作台 | 我的关注、最近更新、推荐内容、待处理草稿聚合首页 |
| 认证会话安全 | 刷新令牌、登出令牌黑名单、全局吊销 |
| 密钥管理 | 密钥加密存储、脱敏展示、按工作空间隔离 |
| 内容安全审核 | 文档入库敏感信息/违规内容扫描与阻断 |
| 统一限流 | 所有 API 按工作空间与 API Key 限流 |
| 订阅计费 | 套餐、订单、发票、续费周期与升降级 |
| 用户组授权 | 用户组批量管理与 ACL 授权 |
| SLA 告警 | 告警规则、事件记录、定时评估 |
| 问答缓存 | 高频问答缓存、命中统计与清理 |
| Feature Flag | 功能开关与灰度比例控制 |
| 数据合规删除 | 用户数据删除申请与审计 |
| 知识对外门户 | 公开帮助中心、自定义域名与品牌 |
| 工单沉淀知识 | 已解决工单一键转知识文档 |
| 多语言 | 中英文界面词条接口 |
| 文档评论协作 | 文档级评论、引用片段、@提及通知、解决/重开 |
| 权限申请审批 | 无权用户在线申请，管理员审批后自动加入 ACL |
| 问答分享 | 生成公开分享链接、过期控制与浏览量统计 |
| 搜索体验层 | 搜索历史、自动补全、热词榜 |
| 团队空间 | 租户内二级团队、成员管理、知识库受控共享 |
| 客户成功 | 租户健康分、使用报告、流失风险标识 |
| 知识质量巡检 | 人工抽检打分、问题记录与结论 |
| 新手引导 | 引导任务清单与完成进度 |
| 答案质量标注 | 多候选答案人工选最佳，反哺检索 |
| 移动端适配 | 全局响应式断点，移动端单列布局与横向表格 |
| 多模态深度问答 | 表格结构化抽取/排序/筛选/导出、表格计算问答、图片 OCR 区域识别、图文知识混合推理 |
| 视觉模型理解 | OpenAI 兼容（GPT-4V/Qwen-VL）与 Claude Vision，OCR 辅助定位与演示降级 |
| AI 模型配置 | 多模型 CRUD、按用途（对话/视觉/向量/重排）切换、密钥加密、连通性测试 |
| Prompt 模板管理 | 变量插值、版本发布、模板渲染与在线运行测试 |
| Function 工具管理 | HTTP 工具注册、参数 Schema、写操作审批标记、在线调用测试 |
| MCP 集成 | 标准 JSON-RPC 客户端（initialize/tools/list/tools/call），工具自动发现与 Agent 联动 |

技术栈：Vue3 + TypeScript + Vite / Python + FastAPI + Pydantic / PostgreSQL + pgvector / Elasticsearch / Redis + Celery / MinIO / Docling + PaddleOCR / BGE-M3 + BGE Reranker / DeepSeek + Qwen / LangGraph + LangSmith / Neo4j / Milvus。

## 目录结构

```
backend/app/api        # REST 接口
backend/app/core       # 配置与安全
backend/app/db         # ORM 模型与会话
backend/app/schemas    # Pydantic 模型
backend/app/services   # 领域服务（RAG、Wiki、图谱、Agent、任务）
backend/app/workers    # Celery worker
frontend/src/views     # 页面：文档管理、智能问答、检索流水线、Wiki、图谱、Agent、配置
```

## 快速开始（演示模式，零外部依赖）

```bash
# 后端
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

演示账号：`demo@knowledge-hub.com` / `Knowledge2026`

启动后自动创建 5 个知识库、5 篇示例文档、Wiki 页面与图谱实体，可直接体验问答与检索。API 文档：http://localhost:8000/docs

演示模式默认使用 SQLite、本地文件存储、内存 BM25、哈希 Embedding、本地线程池和模板回答，无需 Docker 或 API Key。

## 生产模式

```bash
cp .env.example backend/.env
# 修改 DATABASE_URL、LLM_API_KEY、各服务地址与开关
docker compose up -d
pip install -r requirements.txt -r requirements-optional.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
celery -A app.workers.celery_app.celery_app worker -l info
npm run build   # 产物位于 frontend/dist，后端会自动托管
```

关键开关：

- `VECTOR_BACKEND=memory|pgvector|milvus`
- `ELASTICSEARCH_URL` 非空时启用 ES，否则使用内置 BM25
- `EMBEDDING_PROVIDER=demo|local|api`：local 使用 BGE-M3，api 使用 OpenAI 兼容接口
- `RERANKER_PROVIDER=none|local|api`
- `LLM_PROVIDER=demo|deepseek|qwen|openai`，配置 `LLM_API_KEY` 后生成真实回答
- `NEO4J_URI` 与 `LANGGRAPH_ENABLED`、`LANGSMITH_TRACING` 按需开启
- `STORAGE_BACKEND=local|minio`，`USE_CELERY=true` 切换到 Celery

可选依赖见 `backend/requirements-optional.txt`；未安装时对应能力自动降级，不影响系统启动。

## 主要 API（前缀 `/api/v1`）

- `POST /auth/register`、`POST /auth/login`、`GET /auth/me`
- `GET|POST|DELETE /knowledge/bases`、`GET|POST /knowledge/documents`、`POST /knowledge/documents/{id}/reindex`、`GET /knowledge/stats`
- `POST /rag/query`、`POST /rag/search`、`GET /rag/pipeline`
- `GET|POST|PATCH /wiki/pages`、`POST /wiki/generate`、`POST /wiki/pages/{id}/refresh`
- `GET /graph/overview`、`GET /graph/query`、`POST /graph/extract`
- `POST /agent/runs`、`POST /agent/runs/{id}/approve`、`GET|POST /agent/tools`
- `GET|POST /tickets/feedbacks`、`GET|POST|PATCH /tickets`、`POST /tickets/{id}/comments`
- `GET|POST|DELETE /notifications/subscriptions`、`GET /notifications`、`POST /notifications/{id}/read`
- `GET /analytics/overview|top-questions|daily|feedback-distribution|queries`
- `GET|POST /admin/departments`、`GET|PATCH /admin/users`、`PATCH /admin/knowledge-bases/{id}/acl`
- `GET /knowledge/documents/{id}/versions`、`POST /knowledge/documents/{id}/versions/{versionId}/restore`
- `GET /review/queue`、`POST /review/documents/{id}/submit|decision`
- `GET|POST|DELETE /taxonomy/categories|tags`、`PATCH /taxonomy/documents/{id}/meta`
- `POST /search`、`GET|POST /search/favorites`、`DELETE /search/favorites/{id}`
- `GET|POST /eval/datasets`、`GET|POST /eval/datasets/{id}/cases`、`POST /eval/datasets/{id}/run`、`GET /eval/runs`
- `GET|POST /api-keys`、`DELETE /api-keys/{id}`
- `GET|PATCH /profile`、`POST /profile/password`、`PATCH /profile/preferences`、`GET /profile/audit-logs`
- `GET /settings`、`GET /settings/health`
- `GET|POST /enterprise/workspaces`、`POST /enterprise/workspaces/{id}/switch`、`GET|POST|DELETE /enterprise/workspaces/{id}/members`、`GET /enterprise/workspaces/{id}/quota`
- `GET|POST /enterprise/invitations`、`POST /enterprise/invitations/accept`
- `GET|POST|DELETE /enterprise/connectors`、`POST /enterprise/connectors/{id}/sync`、`GET /enterprise/connectors/{id}/logs`
- `GET|PUT /enterprise/sso`、`GET /enterprise/sso/authorize`、`POST /identity/sso/callback`、`GET|POST|PATCH /identity/scim/Users`
- `GET|POST|DELETE /enterprise/dlp-rules`、`POST /enterprise/dlp-check`
- `GET /enterprise/lifecycle`、`PATCH /enterprise/lifecycle/{id}`、`POST /enterprise/lifecycle/{id}/archive`
- `GET|POST /enterprise/approval-flows`、`GET /enterprise/approvals`、`POST /enterprise/approvals/{id}/decision`
- `GET|POST /enterprise/configs`、`POST /enterprise/configs/{id}/activate`、`GET|POST /enterprise/experiments`、`POST /enterprise/experiments/{id}/finish`
- `GET /enterprise/usage`、`GET /enterprise/metrics`
- `GET|POST /enterprise/entity-schemas`、`GET|POST /enterprise/entity-merges`、`POST /enterprise/entity-merges/{id}/apply`、`GET|POST /enterprise/relation-reviews`
- `GET|POST /enterprise/agent-templates`、`GET|POST /enterprise/agent-schedules`
- `GET|POST /enterprise/webhooks`、`POST /enterprise/webhooks/{id}/test`、`GET|POST /enterprise/bots`、`POST /identity/bots/{provider}/callback`
- `GET|POST /enterprise/backups`、`POST /enterprise/backups/export|import`、`GET /enterprise/backups/download`
- `GET /knowledge/documents/{id}/preview`、`GET /knowledge/documents/{id}/file`
- `GET|POST /chat/conversations`、`GET|DELETE /chat/conversations/{id}`、`POST /chat/conversations/{id}/messages`
- `GET /analytics/knowledge-gaps`、`POST /analytics/knowledge-gaps/ticket`、`GET /analytics/document-health`
- `POST /eval/datasets/{id}/import-feedback`
- `GET|POST /creation/templates`、`POST /creation/generate`、`GET|DELETE /creation/outputs/{id}`
- `GET|POST /learning/paths`、`GET|DELETE /learning/paths/{id}`、`POST /learning/paths/{id}/steps|auto-generate`、`POST /learning/steps/{id}/complete`
- `GET|POST /base-templates`、`POST /base-templates/apply`
- `POST /insight/chatbi`、`GET /insight/home`
- `GET /plugins/browser.js`、`GET /plugins/vscode-manifest.json`、`GET /plugins/docs`
- `POST /production/auth/refresh|logout`
- `GET|PUT|DELETE /production/secrets`、`GET /production/content-scans`
- `GET|POST|PUT /production/user-groups`
- `GET /production/subscription`、`POST /production/billing/checkout`、`GET /production/billing/orders|invoices`
- `GET|POST /production/alerts/rules`、`GET /production/alerts/events`、`POST /production/alerts/evaluate`
- `GET /production/cache/stats`、`DELETE /production/cache`
- `GET|POST|PUT /production/feature-flags`
- `GET|POST /production/data-deletion`
- `POST /growth/tickets/{id}/to-knowledge`
- `GET|POST|PUT|DELETE /growth/portals`、`GET /growth/portal/{slug}`、`GET /growth/i18n/{locale}`
- `GET|POST /collab/documents/{id}/comments`、`POST /collab/comments/{id}/resolve`
- `GET|POST /collab/permission-requests`、`POST /collab/permission-requests/{id}/decision`
- `GET|POST /collab/shares`、`GET /collab/shares/{token}`
- `POST /collab/search-events`、`GET /collab/search-suggest`、`GET /collab/search-hot`、`GET /collab/search-history`
- `GET|POST /collab/teams`、`POST /collab/teams/{id}/members`、`GET|POST /collab/knowledge-shares`
- `GET|POST /collab/tenant-health`、`GET|POST /collab/usage-reports`
- `GET|POST /collab/quality-audits`、`GET|POST /collab/onboarding`、`GET|POST /collab/answer-candidates`
- `POST /multimodal/documents/{id}/extract-tables`、`GET /multimodal/tables`、`GET /multimodal/tables/{id}`、`POST /multimodal/tables/ask`、`GET /multimodal/tables/{id}/export`
- `POST /multimodal/images/upload`、`GET /multimodal/images/{id}`、`GET /multimodal/images/{id}/file`、`POST /multimodal/images/ask`
- `POST /multimodal/hybrid/ask`、`GET /multimodal/queries`
- `GET /multimodal/vision/status`、`POST /multimodal/vision/test`
- `GET|POST /ai-platform/models`、`PUT|DELETE /ai-platform/models/{id}`、`POST /ai-platform/models/{id}/default|test`
- `GET|POST /ai-platform/prompts`、`POST /ai-platform/prompts/{id}/publish|run`、`POST /ai-platform/prompts/render`
- `GET|POST /ai-platform/functions`、`POST /ai-platform/functions/{id}/invoke`、`DELETE /ai-platform/functions/{id}`
- `GET|POST /ai-platform/mcp/servers`、`POST /ai-platform/mcp/servers/{id}/sync`、`GET /ai-platform/mcp/tools`、`POST /ai-platform/mcp/call`

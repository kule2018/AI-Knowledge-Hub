import { api } from './http'
import type {
  AdminUser,
  AiModel,
  AgentRun,
  AgentSchedule,
  AgentTemplate,
  AlertEvent,
  AlertRule,
  AnalyticsOverview,
  ApiKeyInfo,
  ApprovalFlow,
  ApprovalInstance,
  AuditItem,
  BackupSnapshot,
  BaseTemplate,
  BotIntegration,
  AnswerCandidate,
  ContentScan,
  DocComment,
  FeatureFlag,
  FunctionTool,
  ImageAsset,
  ImageRegion,
  Invoice,
  McpServer,
  McpTool,
  MultimodalResult,
  OnboardingTask,
  Category,
  ChatMessage,
  CreationOutput,
  CreationTemplate,
  ConfigExperiment,
  Connector,
  ConnectorLog,
  Conversation,
  ConversationDetail,
  Department,
  DlpRule,
  DocItem,
  DocumentHealth,
  DocumentPreview,
  DocumentVersion,
  HomeData,
  KnowledgeGap,
  EntityMerge,
  EntitySchema,
  EvalCase,
  EvalDataset,
  EvalRun,
  Favorite,
  FeedbackItem,
  GraphEdge,
  GraphNode,
  Invitation,
  KnowledgeBase,
  LearningPath,
  LearningPathDetail,
  LearningStep,
  LifecycleDoc,
  NotificationItem,
  Order,
  PermissionRequest,
  Profile,
  PublicPortal,
  QualityAudit,
  QueryShare,
  RelationReview,
  RetrievalConfig,
  SearchHit,
  SearchHot,
  PromptTemplate,
  SecretInfo,
  TableData,
  TeamSpace,
  TenantHealth,
  UsageReport,
  UserGroup,
  VisionStatus,
  Tag,
  PipelineStage,
  QueryLog,
  QueryResult,
  RuntimeSettings,
  Source,
  Stage,
  Subscription,
  Ticket,
  TicketComment,
  ToolItem,
  UsageRecord,
  User,
  Webhook,
  WikiPage,
  Workspace,
  WorkspaceMember,
} from '../types'

export interface TokenResponse {
  access_token: string
  token_type: string
  user: User
}

export const authApi = {
  login: (email: string, password: string) =>
    api.post<TokenResponse>('/auth/login', { email, password }),
  register: (email: string, password: string, display_name?: string) =>
    api.post<TokenResponse>('/auth/register', { email, password, display_name }),
  me: () => api.get<User>('/auth/me'),
}

export const knowledgeApi = {
  bases: () => api.get<KnowledgeBase[]>('/knowledge/bases'),
  createBase: (name: string, description = '') =>
    api.post<KnowledgeBase>('/knowledge/bases', { name, description }),
  deleteBase: (id: number) => api.delete(`/knowledge/bases/${id}`),
  documents: (baseId?: number | null) =>
    api.get<{ items: DocItem[]; total: number }>(
      `/knowledge/documents${baseId ? `?base_id=${baseId}` : ''}`
    ),
  upload: (baseId: number, file: File, tags = '', categoryId?: number | null) => {
    const form = new FormData()
    form.append('base_id', String(baseId))
    form.append('file', file)
    form.append('tags', tags)
    if (categoryId) form.append('category_id', String(categoryId))
    return api.upload<DocItem>('/knowledge/documents', form)
  },
  removeDocument: (id: number) => api.delete(`/knowledge/documents/${id}`),
  reindex: (id: number) => api.post(`/knowledge/documents/${id}/reindex`),
  versions: (id: number) => api.get<DocumentVersion[]>(`/knowledge/documents/${id}/versions`),
  restoreVersion: (docId: number, versionId: number) =>
    api.post(`/knowledge/documents/${docId}/versions/${versionId}/restore`),
  preview: (id: number) => api.get<DocumentPreview>(`/knowledge/documents/${id}/preview`),
  stats: () =>
    api.get<{ base_count: number; visible_docs: number; indexed_docs: number; chunk_count: number }>(
      '/knowledge/stats'
    ),
}

export const ragApi = {
  query: (question: string, baseId?: number | null) =>
    api.post<QueryResult>('/rag/query', { question, base_id: baseId ?? null }),
  search: (query: string, baseId?: number | null) =>
    api.post<{ results: Source[]; pipeline: Stage[] }>('/rag/search', { query, base_id: baseId ?? null }),
  pipeline: () => api.get<PipelineStage[]>('/rag/pipeline'),
}

export const wikiApi = {
  pages: (status?: string) =>
    api.get<{ items: WikiPage[]; total: number }>(`/wiki/pages${status ? `?status=${status}` : ''}`),
  generate: (docId: number) => api.post<WikiPage>('/wiki/generate', { doc_id: docId }),
  update: (id: number, body: Partial<WikiPage>) => api.patch<WikiPage>(`/wiki/pages/${id}`, body),
  refresh: (id: number) => api.post(`/wiki/pages/${id}/refresh`),
}

export const graphApi = {
  overview: () =>
    api.get<{
      nodes: GraphNode[]
      edges: GraphEdge[]
      stats: Record<string, number>
    }>('/graph/overview'),
  query: (entity: string) => api.get<{ nodes: GraphNode[]; edges: any[] }>(`/graph/query?entity=${encodeURIComponent(entity)}`),
}

export const agentApi = {
  runs: () => api.get<AgentRun[]>('/agent/runs'),
  run: (message: string, baseId?: number | null) =>
    api.post<AgentRun>('/agent/runs', { message, base_id: baseId ?? null, hitl: true }),
  approve: (id: number, approved: boolean, comment = '') =>
    api.post<AgentRun>(`/agent/runs/${id}/approve`, { approved, comment }),
  checkpoints: (id: number) => api.get<any[]>(`/agent/runs/${id}/checkpoints`),
  tools: () => api.get<ToolItem[]>('/agent/tools'),
  registerTool: (body: { name: string; description: string; endpoint: string }) =>
    api.post<ToolItem>('/agent/tools', body),
}

export const settingsApi = {
  runtime: () => api.get<RuntimeSettings>('/settings'),
  health: () => api.get<Record<string, string>>('/settings/health'),
}

export const ticketApi = {
  feedbacks: () => api.get<FeedbackItem[]>('/tickets/feedbacks'),
  createFeedback: (body: {
    trace_id: string
    question: string
    rating: number
    reason?: string
    correct_answer?: string
    create_ticket?: boolean
    base_id?: number | null
  }) => api.post<FeedbackItem>('/tickets/feedbacks', body),
  tickets: (status?: string) =>
    api.get<Ticket[]>(`/tickets${status ? `?status=${status}` : ''}`),
  createTicket: (body: { title: string; type?: string; priority?: string; description?: string; base_id?: number | null }) =>
    api.post<Ticket>('/tickets', body),
  updateTicket: (id: number, body: Partial<Ticket>) => api.patch<Ticket>(`/tickets/${id}`, body),
  comments: (id: number) => api.get<TicketComment[]>(`/tickets/${id}/comments`),
  addComment: (id: number, content: string) =>
    api.post<TicketComment>(`/tickets/${id}/comments`, { content }),
}

export const notificationApi = {
  subscriptions: () => api.get<Subscription[]>('/notifications/subscriptions'),
  subscribe: (base_id: number) =>
    api.post<Subscription>('/notifications/subscriptions', { base_id }),
  unsubscribe: (base_id: number) => api.delete(`/notifications/subscriptions/${base_id}`),
  unreadCount: () => api.get<{ count: number }>('/notifications/unread-count'),
  list: (unread = false) => api.get<NotificationItem[]>(`/notifications${unread ? '?unread=true' : ''}`),
  markRead: (id: number) => api.post<NotificationItem>(`/notifications/${id}/read`),
  readAll: () => api.post('/notifications/read-all'),
}

export const analyticsApi = {
  overview: (days = 7) => api.get<AnalyticsOverview>(`/analytics/overview?days=${days}`),
  topQuestions: () => api.get<{ question: string; count: number }[]>('/analytics/top-questions'),
  daily: (days = 7) => api.get<{ day: string; count: number }[]>(`/analytics/daily?days=${days}`),
  distribution: () => api.get<{ rating: number; count: number }[]>('/analytics/feedback-distribution'),
  queries: () => api.get<QueryLog[]>('/analytics/queries'),
  knowledgeGaps: (days = 30) => api.get<KnowledgeGap[]>(`/analytics/knowledge-gaps?days=${days}`),
  gapToTicket: (question: string) =>
    api.post<{ id: number; code: string; title: string }>(
      '/analytics/knowledge-gaps/ticket', { question }
    ),
  documentHealth: () => api.get<DocumentHealth[]>('/analytics/document-health'),
}

export const chatApi = {
  conversations: () => api.get<Conversation[]>('/chat/conversations'),
  create: (body: { title?: string; base_id?: number | null }) =>
    api.post<Conversation>('/chat/conversations', body),
  get: (id: number) => api.get<ConversationDetail>(`/chat/conversations/${id}`),
  remove: (id: number) => api.delete(`/chat/conversations/${id}`),
  send: (id: number, question: string, top_k = 5) =>
    api.post<ChatMessage>(`/chat/conversations/${id}/messages`, { question, top_k }),
}

export const adminApi = {
  departments: () => api.get<Department[]>('/admin/departments'),
  createDepartment: (body: { name: string; description?: string }) =>
    api.post<Department>('/admin/departments', body),
  users: () => api.get<AdminUser[]>('/admin/users'),
  updateUser: (id: number, body: { role?: string; department_id?: number | null; is_active?: boolean }) =>
    api.patch<AdminUser>(`/admin/users/${id}`, body),
  updateAcl: (baseId: number, acl: string[]) =>
    api.patch(`/admin/knowledge-bases/${baseId}/acl`, { acl }),
}

export const reviewApi = {
  queue: (status = 'pending') =>
    api.get<{ items: DocItem[]; total: number }>(`/review/queue?status=${status}`),
  submit: (docId: number, note = '') =>
    api.post(`/review/documents/${docId}/submit`, { note }),
  decide: (docId: number, approved: boolean, note = '') =>
    api.post(`/review/documents/${docId}/decision`, { approved, note }),
}

export const taxonomyApi = {
  categories: () => api.get<Category[]>('/taxonomy/categories'),
  createCategory: (body: { name: string; description?: string }) =>
    api.post<Category>('/taxonomy/categories', body),
  deleteCategory: (id: number) => api.delete(`/taxonomy/categories/${id}`),
  tags: () => api.get<Tag[]>('/taxonomy/tags'),
  createTag: (body: { name: string; color?: string }) => api.post<Tag>('/taxonomy/tags', body),
  deleteTag: (id: number) => api.delete(`/taxonomy/tags/${id}`),
  updateDocMeta: (docId: number, body: { tags?: string[]; category_id?: number | null }) =>
    api.patch(`/taxonomy/documents/${docId}/meta`, body),
}

export const searchApi = {
  search: (body: {
    query: string
    base_id?: number | null
    tags?: string[]
    category_id?: number | null
    top_k?: number
  }) => api.post<SearchHit[]>('/search', body),
  favorites: () => api.get<Favorite[]>('/search/favorites'),
  addFavorite: (body: { doc_id: number; chunk_id?: number | null; title?: string }) =>
    api.post<Favorite>('/search/favorites', body),
  removeFavorite: (id: number) => api.delete(`/search/favorites/${id}`),
}

export const evalApi = {
  datasets: () => api.get<EvalDataset[]>('/eval/datasets'),
  createDataset: (body: { name: string; description?: string; base_id?: number | null }) =>
    api.post<EvalDataset>('/eval/datasets', body),
  cases: (datasetId: number) => api.get<EvalCase[]>(`/eval/datasets/${datasetId}/cases`),
  addCase: (datasetId: number, body: { question: string; expected_answer?: string; expected_doc_ids?: number[] }) =>
    api.post<EvalCase>(`/eval/datasets/${datasetId}/cases`, body),
  deleteCase: (id: number) => api.delete(`/eval/cases/${id}`),
  importFeedback: (datasetId: number, minRating = 3, limit = 50) =>
    api.post<{ message: string; added: number }>(
      `/eval/datasets/${datasetId}/import-feedback?min_rating=${minRating}&limit=${limit}`
    ),
  run: (datasetId: number, baseId?: number | null) =>
    api.post<EvalRun>(`/eval/datasets/${datasetId}/run${baseId ? `?base_id=${baseId}` : ''}`),
  runs: () => api.get<EvalRun[]>('/eval/runs'),
}

export const apiKeyApi = {
  list: () => api.get<ApiKeyInfo[]>('/api-keys'),
  create: (body: { name: string; scopes?: string[]; expires_days?: number | null }) =>
    api.post<ApiKeyInfo>('/api-keys', body),
  revoke: (id: number) => api.delete(`/api-keys/${id}`),
}

export const auditApi = {
  logs: () => api.get<AuditItem[]>('/knowledge/audit-logs'),
}

export const profileApi = {
  get: () => api.get<Profile>('/profile'),
  update: (body: { display_name?: string; email?: string }) => api.patch('/profile', body),
  password: (old_password: string, new_password: string) =>
    api.post('/profile/password', { old_password, new_password }),
  preferences: (preferences: Record<string, any>) =>
    api.patch('/profile/preferences', { preferences }),
  auditLogs: () => api.get<AuditItem[]>('/profile/audit-logs'),
}

export const enterpriseApi = {
  workspaces: () => api.get<Workspace[]>('/enterprise/workspaces'),
  createWorkspace: (body: {
    name: string; slug: string; plan?: string; quota_docs?: number; quota_users?: number
  }) => api.post('/enterprise/workspaces', body),
  switchWorkspace: (id: number) => api.post(`/enterprise/workspaces/${id}/switch`),
  members: (workspaceId: number) => api.get<WorkspaceMember[]>(`/enterprise/workspaces/${workspaceId}/members`),
  addMember: (workspaceId: number, body: { email: string; role?: string }) =>
    api.post(`/enterprise/workspaces/${workspaceId}/members`, body),
  removeMember: (workspaceId: number, userId: number) =>
    api.delete(`/enterprise/workspaces/${workspaceId}/members/${userId}`),
  quota: (workspaceId: number) =>
    api.get<{ docs: number; quota_docs: number; bases: number; members: number; quota_users: number }>(
      `/enterprise/workspaces/${workspaceId}/quota`
    ),
  invitations: () => api.get<Invitation[]>('/enterprise/invitations'),
  invite: (body: { email: string; role?: string; expires_days?: number }) =>
    api.post<Invitation>('/enterprise/invitations', body),
  acceptInvite: (token: string) => api.post('/enterprise/invitations/accept', { token }),

  connectors: () => api.get<Connector[]>('/enterprise/connectors'),
  createConnector: (body: { name: string; type: string; config?: Record<string, any>; sync_interval_minutes?: number }) =>
    api.post<Connector>('/enterprise/connectors', body),
  syncConnector: (id: number) => api.post(`/enterprise/connectors/${id}/sync`),
  connectorLogs: (id: number) => api.get<ConnectorLog[]>(`/enterprise/connectors/${id}/logs`),
  deleteConnector: (id: number) => api.delete(`/enterprise/connectors/${id}`),

  sso: () => api.get<Record<string, any>>('/enterprise/sso'),
  saveSso: (body: Record<string, any>) => api.put('/enterprise/sso', body),
  ssoUrl: (redirectUri: string) =>
    api.get<{ url: string }>(`/enterprise/sso/authorize?redirect_uri=${encodeURIComponent(redirectUri)}`),
  dlpRules: () => api.get<DlpRule[]>('/enterprise/dlp-rules'),
  createDlp: (body: { name: string; pattern: string; action?: string; enabled?: boolean }) =>
    api.post<DlpRule>('/enterprise/dlp-rules', body),
  deleteDlp: (id: number) => api.delete(`/enterprise/dlp-rules/${id}`),
  checkDlp: (text: string) =>
    api.post<{ masked: string; blocked: boolean }>(`/enterprise/dlp-check?text=${encodeURIComponent(text)}`),

  lifecycle: () => api.get<LifecycleDoc[]>('/enterprise/lifecycle'),
  updateLifecycle: (id: number, body: { owner_id?: number | null; expires_at?: string | null; lifecycle_status: string }) =>
    api.patch(`/enterprise/lifecycle/${id}`, body),
  archiveDoc: (id: number) => api.post(`/enterprise/lifecycle/${id}/archive`),

  approvalFlows: () => api.get<ApprovalFlow[]>('/enterprise/approval-flows'),
  createFlow: (body: { name: string; steps: Array<Record<string, any>>; enabled?: boolean }) =>
    api.post<ApprovalFlow>('/enterprise/approval-flows', body),
  approvals: () => api.get<ApprovalInstance[]>('/enterprise/approvals'),
  approvalDecision: (id: number, decision: string, comment = '') =>
    api.post(`/enterprise/approvals/${id}/decision?decision=${decision}&comment=${encodeURIComponent(comment)}`),

  configs: () => api.get<RetrievalConfig[]>('/enterprise/configs'),
  createConfig: (body: { name: string; config: Record<string, any> }) =>
    api.post<RetrievalConfig>('/enterprise/configs', body),
  activateConfig: (id: number) => api.post(`/enterprise/configs/${id}/activate`),
  experiments: () => api.get<ConfigExperiment[]>('/enterprise/experiments'),
  createExperiment: (body: { name: string; config_a_id: number; config_b_id: number }) =>
    api.post<ConfigExperiment>('/enterprise/experiments', body),
  finishExperiment: (id: number, winnerId: number) =>
    api.post(`/enterprise/experiments/${id}/finish?winner_id=${winnerId}`),
  usage: () => api.get<UsageRecord[]>('/enterprise/usage'),
  metrics: () => api.text('/enterprise/metrics'),

  entitySchemas: () => api.get<EntitySchema[]>('/enterprise/entity-schemas'),
  createSchema: (body: { name: string; entity_type?: string; color?: string; rules?: string[] }) =>
    api.post<EntitySchema>('/enterprise/entity-schemas', body),
  entityMerges: () => api.get<EntityMerge[]>('/enterprise/entity-merges'),
  createMerge: (body: { source_ids: number[]; target_id: number }) =>
    api.post<EntityMerge>('/enterprise/entity-merges', body),
  applyMerge: (id: number) => api.post(`/enterprise/entity-merges/${id}/apply`),
  relationReviews: () => api.get<RelationReview[]>('/enterprise/relation-reviews'),
  createReview: (body: { edge_id: number; decision: string }) =>
    api.post<RelationReview>('/enterprise/relation-reviews', body),

  agentTemplates: () => api.get<AgentTemplate[]>('/enterprise/agent-templates'),
  createTemplate: (body: { name: string; description?: string; config?: Record<string, any>; is_public?: boolean }) =>
    api.post<AgentTemplate>('/enterprise/agent-templates', body),
  agentSchedules: () => api.get<AgentSchedule[]>('/enterprise/agent-schedules'),
  createSchedule: (body: { template_id: number; cron?: string; enabled?: boolean }) =>
    api.post<AgentSchedule>('/enterprise/agent-schedules', body),
  webhooks: () => api.get<Webhook[]>('/enterprise/webhooks'),
  createWebhook: (body: { url: string; events?: string[]; secret?: string; enabled?: boolean }) =>
    api.post<Webhook>('/enterprise/webhooks', body),
  testWebhook: (id: number) => api.post(`/enterprise/webhooks/${id}/test`),
  bots: () => api.get<BotIntegration[]>('/enterprise/bots'),
  createBot: (body: { provider?: string; token?: string; config?: Record<string, any>; enabled?: boolean }) =>
    api.post<BotIntegration>('/enterprise/bots', body),

  backups: () => api.get<BackupSnapshot[]>('/enterprise/backups'),
  exportBackup: () => api.post<{ file_key: string }>('/enterprise/backups/export'),
  importBackup: (fileKey: string) =>
    api.post<{ message: string; documents: number }>(`/enterprise/backups/import?file_key=${encodeURIComponent(fileKey)}`),
}

export const creationApi = {
  templates: () => api.get<CreationTemplate[]>('/creation/templates'),
  createTemplate: (body: { name: string; category?: string; prompt?: string; enabled?: boolean }) =>
    api.post<CreationTemplate>('/creation/templates', body),
  generate: (body: { template_id: number; base_id?: number | null; topic?: string; top_k?: number }) =>
    api.post<CreationOutput>('/creation/generate', body),
  outputs: () => api.get<CreationOutput[]>('/creation/outputs'),
  remove: (id: number) => api.delete(`/creation/outputs/${id}`),
}

export const learningApi = {
  paths: () => api.get<LearningPath[]>('/learning/paths'),
  create: (body: { name: string; description?: string; role?: string }) =>
    api.post<LearningPath>('/learning/paths', body),
  get: (id: number) => api.get<LearningPathDetail>(`/learning/paths/${id}`),
  remove: (id: number) => api.delete(`/learning/paths/${id}`),
  addStep: (pathId: number, body: { title?: string; doc_id?: number | null; chunk_id?: number | null; note?: string }) =>
    api.post<LearningStep>(`/learning/paths/${pathId}/steps`, body),
  complete: (stepId: number) => api.post<{ completed: boolean }>(`/learning/steps/${stepId}/complete`),
  autoGenerate: (pathId: number, baseId?: number | null) =>
    api.post<{ message: string; created: number }>(
      `/learning/paths/${pathId}/auto-generate${baseId ? `?base_id=${baseId}` : ''}`
    ),
}

export const baseTemplateApi = {
  list: () => api.get<BaseTemplate[]>('/base-templates'),
  apply: (templateId: number, name?: string) =>
    api.post<{ id: number; name: string; categories: number; tags: number }>('/base-templates/apply', {
      template_id: templateId,
      name,
    }),
}

export const insightApi = {
  chatbi: (question: string) =>
    api.post<{ answer: string; data: Record<string, any>; chart: Array<{ label: string; value: number }> }>(
      '/insight/chatbi', { question }
    ),
  home: () => api.get<HomeData>('/insight/home'),
}

export const pluginApi = {
  browserScript: () => api.text('/plugins/browser.js'),
  ideManifest: () => api.text('/plugins/vscode-manifest.json'),
  docs: () => api.text('/plugins/docs'),
}

export const productionApi = {
  refresh: (refreshToken: string) =>
    api.post<{ access_token: string; token_type: string }>(
      `/production/auth/refresh?refresh_token=${encodeURIComponent(refreshToken)}`
    ),
  logout: (accessToken: string, refreshToken = '') =>
    api.post('/production/auth/logout', { access_token: accessToken, refresh_token: refreshToken }),
  secrets: () => api.get<SecretInfo[]>('/production/secrets'),
  saveSecret: (name: string, value: string) => api.put('/production/secrets', { name, value }),
  deleteSecret: (name: string) => api.delete(`/production/secrets/${encodeURIComponent(name)}`),
  contentScans: () => api.get<ContentScan[]>('/production/content-scans'),
  userGroups: () => api.get<UserGroup[]>('/production/user-groups'),
  createUserGroup: (body: { name: string; description?: string; user_ids?: number[] }) =>
    api.post('/production/user-groups', body),
  updateUserGroup: (id: number, body: { name: string; description?: string; user_ids?: number[] }) =>
    api.put(`/production/user-groups/${id}`, body),
  subscription: () => api.get<Subscription>('/production/subscription'),
  checkout: (plan: string, period = 'monthly') =>
    api.post('/production/billing/checkout', { plan, period }),
  orders: () => api.get<Order[]>('/production/billing/orders'),
  invoices: () => api.get<Invoice[]>('/production/billing/invoices'),
  alertRules: () => api.get<AlertRule[]>('/production/alerts/rules'),
  createAlertRule: (body: Partial<AlertRule>) => api.post('/production/alerts/rules', body),
  alertEvents: () => api.get<AlertEvent[]>('/production/alerts/events'),
  evaluateAlerts: () => api.post<{ fired: number }>('/production/alerts/evaluate'),
  cacheStats: () => api.get<{ entries: number; hits: number; active: number }>('/production/cache/stats'),
  clearCache: () => api.delete('/production/cache'),
  featureFlags: () => api.get<FeatureFlag[]>('/production/feature-flags'),
  createFeatureFlag: (body: Partial<FeatureFlag>) => api.post('/production/feature-flags', body),
  updateFeatureFlag: (id: number, body: Partial<FeatureFlag>) => api.put(`/production/feature-flags/${id}`, body),
  requestDeletion: (reason = '') => api.post('/production/data-deletion', { reason }),
  deletionRequests: () => api.get<any[]>('/production/data-deletion'),
}

export const growthApi = {
  ticketToKnowledge: (ticketId: number, body: { base_id: number; answer?: string; require_review?: boolean }) =>
    api.post(`/growth/tickets/${ticketId}/to-knowledge`, body),
  portals: () => api.get<PublicPortal[]>('/growth/portals'),
  createPortal: (body: Partial<PublicPortal>) => api.post('/growth/portals', body),
  updatePortal: (id: number, body: Partial<PublicPortal>) => api.put(`/growth/portals/${id}`, body),
  deletePortal: (id: number) => api.delete(`/growth/portals/${id}`),
  i18n: (locale: string) => api.get<Record<string, string>>(`/growth/i18n/${locale}`),
}

export const collabApi = {
  comments: (docId: number) => api.get<DocComment[]>(`/collab/documents/${docId}/comments`),
  addComment: (docId: number, body: {
    content: string; quote?: string; mentions?: number[]; parent_id?: number | null
  }) => api.post<DocComment>(`/collab/documents/${docId}/comments`, body),
  resolveComment: (id: number) => api.post(`/collab/comments/${id}/resolve`),

  requestPermission: (body: { base_id?: number | null; doc_id?: number | null; reason?: string }) =>
    api.post('/collab/permission-requests', body),
  permissionRequests: () => api.get<PermissionRequest[]>('/collab/permission-requests'),
  decidePermission: (id: number, approved: boolean, note = '') =>
    api.post(`/collab/permission-requests/${id}/decision`, { approved, note }),

  createShare: (body: { question: string; answer: string; sources?: any[]; ttl_hours?: number }) =>
    api.post<QueryShare>('/collab/shares', body),
  getShare: (token: string) => api.get<{ question: string; answer: string; sources: any[]; views: number }>(
    `/collab/shares/${token}`
  ),
  listShares: () => api.get<QueryShare[]>('/collab/shares'),

  recordSearch: (query: string, resultCount = 0) =>
    api.post('/collab/search-events', { query, result_count: resultCount }),
  searchSuggest: (q: string) => api.get<Array<{ query: string }>>(`/collab/search-suggest?q=${encodeURIComponent(q)}`),
  searchHot: () => api.get<SearchHot[]>('/collab/search-hot'),
  searchHistory: () => api.get<Array<{ query: string; result_count: number; created_at: string }>>('/collab/search-history'),

  teams: () => api.get<TeamSpace[]>('/collab/teams'),
  createTeam: (body: { name: string; description?: string; owner_id?: number | null }) =>
    api.post('/collab/teams', body),
  addTeamMembers: (teamId: number, userIds: number[]) =>
    api.post(`/collab/teams/${teamId}/members`, { user_ids: userIds }),
  knowledgeShares: () => api.get<any[]>('/collab/knowledge-shares'),
  shareKnowledge: (body: {
    base_id: number; from_team_id?: number | null; to_team_id?: number | null; permission?: string
  }) => api.post('/collab/knowledge-shares', body),

  tenantHealth: () => api.get<TenantHealth[]>('/collab/tenant-health'),
  refreshTenantHealth: () => api.post<TenantHealth>('/collab/tenant-health/refresh'),
  usageReports: () => api.get<UsageReport[]>('/collab/usage-reports'),
  createUsageReport: () => api.post<UsageReport>('/collab/usage-reports'),
  qualityAudits: () => api.get<QualityAudit[]>('/collab/quality-audits'),
  createQualityAudit: (docId: number, body: {
    score?: number; result?: string; issues?: string[]; note?: string
  }) => api.post<QualityAudit>(`/collab/quality-audits?doc_id=${docId}`, body),

  onboarding: () => api.get<OnboardingTask[]>('/collab/onboarding'),
  completeOnboarding: (id: number) => api.post(`/collab/onboarding/${id}/complete`),
  answerCandidates: () => api.get<AnswerCandidate[]>('/collab/answer-candidates'),
  createAnswerCandidate: (body: { question: string; content: string; source?: string; score?: number }) =>
    api.post<AnswerCandidate>('/collab/answer-candidates', body),
  selectAnswerCandidate: (id: number) => api.post(`/collab/answer-candidates/${id}/select`),
}

export const multimodalApi = {
  extractTables: (docId: number) => api.post<{ message: string; created: number }>(`/multimodal/documents/${docId}/extract-tables`),
  tables: (docId?: number) => api.get<TableData[]>(`/multimodal/tables${docId ? `?doc_id=${docId}` : ''}`),
  getTable: (id: number) => api.get<TableData>(`/multimodal/tables/${id}`),
  askTable: (question: string, tableIds: number[]) =>
    api.post<{ answer: string; confidence: number; table_ids: number[] }>('/multimodal/tables/ask', { question, table_ids: tableIds }),
  exportTable: (id: number) => window.open(`/api/v1/multimodal/tables/${id}/export`),

  uploadImage: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.upload<{ id: number; file_key: string; text: string; confidence: number; regions: ImageRegion[] }>('/multimodal/images/upload', form)
  },
  getImage: (id: number) => api.get<ImageAsset>(`/multimodal/images/${id}`),
  imageUrl: (id: number) => `/api/v1/multimodal/images/${id}/file`,
  askImage: (imageId: number, question: string) =>
    api.post<MultimodalResult>(
      `/multimodal/images/ask?image_id=${imageId}&question=${encodeURIComponent(question)}`
    ),
  visionStatus: () => api.get<VisionStatus>('/multimodal/vision/status'),
  visionTest: (question: string, imageId?: number | null) =>
    api.post<{ answer: string; provider: string; model: string; model_used: boolean }>(
      `/multimodal/vision/test?question=${encodeURIComponent(question)}${imageId ? `&image_id=${imageId}` : ''}`
    ),

  hybridAsk: (question: string, options: { imageId?: number | null; tableIds?: number[]; baseId?: number | null }) => {
    const form = new FormData()
    form.append('question', question)
    if (options.imageId) form.append('image_id', String(options.imageId))
    if (options.tableIds?.length) form.append('table_ids', options.tableIds.join(','))
    if (options.baseId) form.append('base_id', String(options.baseId))
    return api.upload<MultimodalResult>('/multimodal/hybrid/ask', form)
  },
  queries: () => api.get<any[]>('/multimodal/queries'),
}

export const aiPlatformApi = {
  models: () => api.get<AiModel[]>('/ai-platform/models'),
  createModel: (body: Record<string, any>) => api.post('/ai-platform/models', body),
  updateModel: (id: number, body: Record<string, any>) => api.put(`/ai-platform/models/${id}`, body),
  deleteModel: (id: number) => api.delete(`/ai-platform/models/${id}`),
  setDefaultModel: (id: number) => api.post(`/ai-platform/models/${id}/default`),
  testModel: (body: { model_id?: number | null; purpose?: string; message?: string }) =>
    api.post<{ answer: string; model: string; provider: string; demo: boolean }>('/ai-platform/models/test', body),

  prompts: () => api.get<PromptTemplate[]>('/ai-platform/prompts'),
  createPrompt: (body: Record<string, any>) => api.post('/ai-platform/prompts', body),
  publishPrompt: (id: number) => api.post(`/ai-platform/prompts/${id}/publish`),
  renderPrompt: (body: { prompt_id?: number | null; key?: string; variables?: Record<string, any> }) =>
    api.post<{ system: string; user: string; key: string; version: number }>('/ai-platform/prompts/render', body),
  runPrompt: (id: number, body: { variables?: Record<string, any> }) =>
    api.post<{ answer: string; system: string; user: string }>(`/ai-platform/prompts/${id}/run`, body),

  functions: () => api.get<FunctionTool[]>('/ai-platform/functions'),
  createFunction: (body: Record<string, any>) => api.post('/ai-platform/functions', body),
  invokeFunction: (id: number, args: Record<string, any>) =>
    api.post(`/ai-platform/functions/${id}/invoke`, args),
  deleteFunction: (id: number) => api.delete(`/ai-platform/functions/${id}`),

  mcpServers: () => api.get<McpServer[]>('/ai-platform/mcp/servers'),
  createMcp: (body: Record<string, any>) => api.post('/ai-platform/mcp/servers', body),
  syncMcp: (id: number) => api.post<{ message: string; tools: number; status: string }>(`/ai-platform/mcp/servers/${id}/sync`),
  deleteMcp: (id: number) => api.delete(`/ai-platform/mcp/servers/${id}`),
  mcpTools: () => api.get<McpTool[]>('/ai-platform/mcp/tools'),
  callMcp: (tool: string, args: Record<string, any>) =>
    api.post('/ai-platform/mcp/call', { tool, arguments: args }),
}

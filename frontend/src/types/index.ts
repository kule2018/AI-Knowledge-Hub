export interface User {
  id: number
  email: string
  display_name?: string | null
  role: string
  is_active: boolean
}

export interface KnowledgeBase {
  id: number
  name: string
  description: string
  acl: string[]
  created_at: string
}

export interface DocItem {
  id: number
  base_id: number
  name: string
  file_size: number
  mime_type: string
  status: string
  review_status: string
  review_note: string
  tags: string[]
  category_id: number | null
  submitted_at?: string | null
  version: number
  error?: string
  created_at: string
  updated_at: string
}

export interface Stage {
  name: string
  label: string
  detail: string
  elapsed_ms: number
}

export interface Source {
  chunk_id: number
  doc_id: number
  doc_name: string
  seq: number
  score: number
  content: string
  base_id: number
  page_no?: number | null
  content_type?: string
  bbox?: Record<string, any> | null
}

export interface Conversation {
  id: number
  workspace_id?: number | null
  user_id: number
  title: string
  base_id: number | null
  created_at?: string
  updated_at?: string
}

export interface ChatMessage {
  id: number
  conversation_id: number
  role: string
  content: string
  sources: Source[]
  pipeline: Array<Record<string, any>>
  trace_id?: string | null
  rating?: number | null
  created_at?: string
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[]
}

export interface DocumentPreview {
  doc: {
    id: number
    name: string
    version: number
    mime_type: string
    file_size: number
  }
  chunks: Array<{
    id: number
    seq: number
    level: string
    content: string
    page_no: number | null
    content_type: string
    bbox: Record<string, any> | null
  }>
  page_count: number
}

export interface KnowledgeGap {
  question: string
  type: string
  count: number
  avg_rating: number | null
  sample: string
  base_id: number | null
}

export interface DocumentHealth {
  id: number
  name: string
  base_id: number
  score: number
  level: string
  reasons: string[]
  owner_id: number | null
  last_accessed_at: string | null
}

export interface QueryResult {
  answer: string
  sources: Source[]
  rewritten_queries: string[]
  pipeline: Stage[]
  trace_id: string
  demo: boolean
}

export interface PipelineStage {
  key: string
  label: string
  description: string
  config: string
  enabled: boolean
}

export interface WikiPage {
  id: number
  base_id: number
  doc_id: number | null
  title: string
  summary: string
  content: string
  status: string
  version: number
  source_version: number
  linked_page_ids: number[]
  review_note: string
  created_at: string
  updated_at: string
}

export interface GraphNode {
  id: number
  name: string
  type: string
  description: string
  doc_ids: number[]
  mentions: number
}

export interface GraphEdge {
  id: number
  source_id: number
  target_id: number
  relation: string
  weight: number
  doc_ids: number[]
}

export interface AgentRun {
  id: number
  thread_id: string
  status: string
  message: string
  route: string
  output: Record<string, any>
  pending: Record<string, any>
  error: string
  created_at: string
  updated_at: string
}

export interface ToolItem {
  name: string
  description: string
  source: string
  requires_approval: boolean
}

export interface RuntimeSettings {
  app_name: string
  environment: string
  demo_mode: boolean
  storage_backend: string
  vector_backend: string
  lexical_backend: string
  embedding_provider: string
  embedding_model: string
  reranker_provider: string
  reranker_model: string
  llm_provider: string
  llm_model: string
  use_celery: boolean
  langgraph: boolean
  langsmith: boolean
  neo4j: boolean
  top_k: number
  rrf_k: number
  chunk_size: number
  child_chunk_size: number
  demo_seed: boolean
}

export interface Department {
  id: number
  name: string
  parent_id: number | null
  description: string
}

export interface AdminUser {
  id: number
  email: string
  display_name: string | null
  role: string
  department_id: number | null
  is_active: boolean
  created_at: string
}

export interface QueryLog {
  id: number
  user_id: number | null
  base_id: number | null
  question: string
  answer_preview: string
  trace_id: string
  latency_ms: number
  source_count: number
  created_at: string
}

export interface FeedbackItem {
  id: number
  user_id: number | null
  query_log_id: number | null
  trace_id: string
  question: string
  rating: number
  reason: string
  correct_answer: string
  created_at: string
}

export interface Ticket {
  id: number
  code: string
  title: string
  type: string
  priority: string
  status: string
  source: string
  user_id: number | null
  assignee_id: number | null
  base_id: number | null
  doc_id: number | null
  description: string
  resolution: string
  created_at: string
  updated_at: string
}

export interface TicketComment {
  id: number
  ticket_id: number
  user_id: number | null
  content: string
  created_at: string
}

export interface NotificationItem {
  id: number
  user_id: number
  type: string
  title: string
  content: string
  link: string
  is_read: boolean
  created_at: string
}

export interface Subscription {
  id: number
  user_id: number
  base_id: number
  created_at: string
}

export interface DocumentVersion {
  id: number
  doc_id: number
  version: number
  file_size: number
  name: string
  note: string
  created_at: string
}

export interface AnalyticsOverview {
  query_count: number
  avg_latency_ms: number
  feedback_count: number
  avg_rating: number
  open_tickets: number
  resolved_tickets: number
  base_count: number
  indexed_docs: number
}

export interface Category {
  id: number
  name: string
  parent_id: number | null
  description: string
}

export interface Tag {
  id: number
  name: string
  color: string
}

export interface SearchHit {
  chunk_id: number
  doc_id: number
  doc_name: string
  base_id: number
  score: number
  snippet: string
  tags: string[]
}

export interface Favorite {
  id: number
  user_id: number
  base_id: number | null
  doc_id: number | null
  chunk_id: number | null
  title: string
  created_at: string
}

export interface EvalDataset {
  id: number
  name: string
  description: string
  base_id: number | null
  created_at: string
}

export interface EvalCase {
  id: number
  dataset_id: number
  question: string
  expected_answer: string
  expected_doc_ids: number[]
}

export interface EvalRun {
  id: number
  dataset_id: number
  base_id: number | null
  status: string
  total: number
  recall_at_k: number
  mrr: number
  avg_latency_ms: number
  details: Array<Record<string, any>>
  created_at: string
}

export interface ApiKeyInfo {
  id: number
  user_id: number
  name: string
  key_prefix: string
  scopes: string[]
  last_used_at: string | null
  expires_at: string | null
  revoked: boolean
  created_at: string
  api_key?: string
}

export interface Profile {
  id: number
  email: string
  display_name: string | null
  role: string
  department_id: number | null
  preferences: Record<string, any>
}

export interface AuditItem {
  id: number
  user_id: number | null
  action: string
  target_type: string
  target_id: string
  detail: Record<string, any>
  created_at: string
}

export interface Workspace {
  id: number
  name: string
  slug: string
  plan: string
  quota_docs: number
  quota_users: number
  rate_limit_per_minute: number
  watermark_enabled: boolean
  download_disabled: boolean
  retention_days: number
  current: boolean
}

export interface WorkspaceMember {
  id: number
  workspace_id: number
  user_id: number
  role: string
  status: string
  email: string
}

export interface Invitation {
  id: number
  workspace_id: number
  email: string
  role: string
  token: string
  expires_at: string | null
  accepted_by: number | null
}

export interface Connector {
  id: number
  workspace_id: number
  name: string
  type: string
  config: Record<string, any>
  status: string
  sync_interval_minutes: number
  last_sync_at: string | null
  next_sync_at: string | null
}

export interface ConnectorLog {
  id: number
  status: string
  added: number
  updated: number
  failed: number
  message: string
  created_at: string
}

export interface DlpRule {
  id: number
  name: string
  pattern: string
  action: string
  enabled: boolean
}

export interface LifecycleDoc {
  id: number
  name: string
  owner_id: number | null
  expires_at: string | null
  last_accessed_at: string | null
  lifecycle_status: string
}

export interface ApprovalFlow {
  id: number
  name: string
  steps: Array<Record<string, any>>
  enabled: boolean
}

export interface ApprovalInstance {
  id: number
  doc_id: number
  flow_id: number
  current_step: number
  status: string
}

export interface RetrievalConfig {
  id: number
  name: string
  config: Record<string, any>
  version: number
  status: string
  created_at: string
}

export interface ConfigExperiment {
  id: number
  name: string
  config_a_id: number
  config_b_id: number
  status: string
  metrics: Record<string, any>
}

export interface UsageRecord {
  id: number
  endpoint: string
  tokens_in: number
  tokens_out: number
  cost: number
  latency_ms: number
  created_at: string
}

export interface EntitySchema {
  id: number
  name: string
  entity_type: string
  color: string
  rules: string[]
}

export interface EntityMerge {
  id: number
  source_ids: number[]
  target_id: number
  status: string
}

export interface RelationReview {
  id: number
  edge_id: number
  decision: string
}

export interface AgentTemplate {
  id: number
  name: string
  description: string
  config: Record<string, any>
  is_public: boolean
}

export interface AgentSchedule {
  id: number
  template_id: number
  cron: string
  enabled: boolean
  last_run_at: string | null
}

export interface Webhook {
  id: number
  url: string
  events: string[]
  enabled: boolean
}

export interface BotIntegration {
  id: number
  provider: string
  enabled: boolean
  config: Record<string, any>
}

export interface BackupSnapshot {
  id: number
  name: string
  file_key: string
  size: number
  status: string
  created_at: string
}

export interface CreationTemplate {
  id: number
  workspace_id?: number | null
  name: string
  category: string
  prompt: string
  enabled: boolean
  created_at?: string
}

export interface CreationOutput {
  id: number
  template_id: number | null
  title: string
  content: string
  base_id: number | null
  doc_ids: number[]
  created_at?: string
}

export interface LearningPath {
  id: number
  workspace_id?: number | null
  name: string
  description: string
  role: string
  created_at?: string
}

export interface LearningStep {
  id: number
  path_id: number
  title: string
  doc_id: number | null
  chunk_id: number | null
  seq: number
  note: string
  completed: boolean
}

export interface LearningPathDetail extends LearningPath {
  steps: LearningStep[]
  completed: number
}

export interface BaseTemplate {
  id: number
  name: string
  category: string
  description: string
  categories: string[]
  tags: string[]
  config: Record<string, any>
  is_builtin: boolean
}

export interface HomeData {
  favorites: Array<{ id: number; title: string; doc_id: number | null; chunk_id: number | null }>
  recent: Array<{ id: number; name: string; base_id: number; updated_at: string; version: number }>
  recommended: Array<{ id: number; name: string; base_id: number; reason: string }>
  drafts: Array<{ id: number; name: string; review_status: string }>
  stats: { queries: number; conversations: number; visible_docs: number }
}

export interface SecretInfo {
  id: number
  name: string
  provider: string
  updated_at: string
  masked: string
}

export interface ContentScan {
  id: number
  workspace_id: number | null
  doc_id: number | null
  target_type: string
  status: string
  findings: Array<Record<string, any>>
  scanner: string
  created_at: string
}

export interface UserGroup {
  id: number
  name: string
  description: string
  members: number[]
}

export interface Subscription {
  id: number
  workspace_id: number
  plan: string
  status: string
  seat_count: number
  amount_cents: number
  currency: string
  current_period_start: string | null
  current_period_end: string | null
  cancel_at_period_end: boolean
  created_at: string
}

export interface Order {
  id: number
  order_no: string
  plan: string
  amount_cents: number
  status: string
  paid_at: string | null
}

export interface Invoice {
  id: number
  invoice_no: string
  amount_cents: number
  status: string
  issued_at: string
}

export interface AlertRule {
  id: number
  workspace_id: number
  name: string
  metric: string
  operator: string
  threshold: number
  window_minutes: number
  channels: string[]
  enabled: boolean
}

export interface AlertEvent {
  id: number
  rule_id: number
  workspace_id: number
  value: number
  message: string
  status: string
  created_at: string
}

export interface FeatureFlag {
  id: number
  workspace_id: number | null
  key: string
  enabled: boolean
  rollout_percentage: number
  user_ids: number[]
}

export interface PublicPortal {
  id: number
  slug: string
  name: string
  base_ids: number[]
  domain: string
  branding: Record<string, any>
  enabled: boolean
}

export interface DocComment {
  id: number
  workspace_id: number | null
  doc_id: number
  user_id: number
  content: string
  quote: string
  mentions: number[]
  resolved: boolean
  parent_id: number | null
  created_at?: string
}

export interface PermissionRequest {
  id: number
  user_id: number
  base_id: number | null
  doc_id: number | null
  reason: string
  status: string
  reviewed_by: number | null
  created_at?: string
}

export interface QueryShare {
  token: string
  url: string
  question?: string
  answer?: string
  views?: number
  expires_at?: string
}

export interface SearchHot {
  query: string
  count: number
}

export interface TeamSpace {
  id: number
  name: string
  description: string
  owner_id: number | null
  members: number[]
}

export interface TenantHealth {
  id?: number
  workspace_id: number
  period: string
  score: number
  active_users: number
  queries: number
  docs_added: number
  feedback_avg: number
  risk: string
  detail: Record<string, any>
  created_at?: string
}

export interface UsageReport {
  id: number
  workspace_id: number
  period: string
  content: string
  metrics: Record<string, any>
  created_at?: string
}

export interface QualityAudit {
  id: number
  doc_id: number
  auditor_id: number | null
  score: number
  result: string
  issues: string[]
  note: string
  audited_at?: string
}

export interface OnboardingTask {
  id: number
  key: string
  title: string
  description: string
  target_url: string
  completed: boolean
  completed_at?: string
}

export interface AnswerCandidate {
  id: number
  question: string
  content: string
  source: string
  score: number
  selected: boolean
}

export interface TableData {
  id: number
  doc_id: number
  chunk_id: number | null
  base_id: number | null
  name: string
  headers: string[]
  rows: any[][]
  page_no: number | null
  sheet_name: string
  confidence: number
}

export interface ImageAsset {
  id: number
  doc_id: number | null
  file_key: string
  page_no: number | null
  bbox: { regions?: ImageRegion[] }
  text: string
  confidence: number
  width: number | null
  height: number | null
  source: string
}

export interface ImageRegion {
  text: string
  confidence: number
  bbox: number[][]
}

export interface MultimodalResult {
  answer: string
  sources?: Source[]
  tables?: Array<{ id: number; name: string }>
  regions?: ImageRegion[]
  image_id?: number | null
  confidence?: number
  model_used?: boolean
  model?: string
  provider?: string
}

export interface VisionStatus {
  enabled: boolean
  provider: string
  model: string
  reason?: string
  has_ocr_fallback?: boolean
}

export interface AiModel {
  id: number
  workspace_id: number | null
  name: string
  provider: string
  base_url: string
  model: string
  purpose: string
  is_default: boolean
  enabled: boolean
  max_tokens: number
  temperature: number
  capabilities: string[]
  updated_at?: string
  has_key: boolean
}

export interface PromptTemplate {
  id: number
  key: string
  name: string
  category: string
  system_prompt: string
  user_prompt: string
  variables: string[]
  version: number
  status: string
  is_active: boolean
  updated_at?: string
}

export interface FunctionTool {
  id?: number
  name: string
  description: string
  source: string
  endpoint?: string
  method?: string
  parameters: Record<string, any>
  requires_approval: boolean
  enabled?: boolean
}

export interface McpServer {
  id: number
  name: string
  url: string
  transport: string
  status: string
  enabled: boolean
  last_sync_at?: string
  error?: string
  tools: number
}

export interface McpTool {
  id: number
  server_id: number
  name: string
  description: string
  input_schema: Record<string, any>
  enabled: boolean
}

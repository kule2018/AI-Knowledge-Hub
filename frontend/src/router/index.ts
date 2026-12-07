import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import AppLayout from '../layouts/AppLayout.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'), meta: { title: '登录' } },
    { path: '/register', name: 'register', component: () => import('../views/RegisterView.vue'), meta: { title: '注册' } },
    {
      path: '/',
      component: AppLayout,
      redirect: '/knowledge',
      children: [
        { path: 'dashboard', name: 'dashboard', component: () => import('../views/DashboardView.vue'), meta: { title: '运营看板', group: '知识管理' } },
        { path: 'workbench', name: 'workbench', component: () => import('../views/WorkbenchView.vue'), meta: { title: '个性化工作台', group: '知识管理' } },
        { path: 'knowledge', name: 'knowledge', component: () => import('../views/KnowledgeView.vue'), meta: { title: '文档管理', group: '知识管理' } },
        { path: 'review', name: 'review', component: () => import('../views/ReviewView.vue'), meta: { title: '文档审核', group: '知识管理' } },
        { path: 'search', name: 'search', component: () => import('../views/SearchView.vue'), meta: { title: '全局搜索与收藏', group: '知识管理' } },
        { path: 'knowledge-health', name: 'knowledge-health', component: () => import('../views/KnowledgeHealthView.vue'), meta: { title: '知识运营', group: '知识管理' } },
        { path: 'chat', name: 'chat', component: () => import('../views/ChatView.vue'), meta: { title: '智能问答', group: '知识管理' } },
        { path: 'multimodal', name: 'multimodal', component: () => import('../views/MultimodalView.vue'), meta: { title: '多模态问答', group: '知识管理' } },
        { path: 'ai-platform', name: 'ai-platform', component: () => import('../views/AiPlatformView.vue'), meta: { title: 'AI 平台配置', group: '智能中枢' } },
        { path: 'pipeline', name: 'pipeline', component: () => import('../views/PipelineView.vue'), meta: { title: '检索流水线', group: '知识管理' } },
        { path: 'wiki', name: 'wiki', component: () => import('../views/WikiView.vue'), meta: { title: 'LLM Wiki', group: '智能中枢' } },
        { path: 'graph', name: 'graph', component: () => import('../views/GraphView.vue'), meta: { title: '知识图谱', group: '智能中枢' } },
        { path: 'agent', name: 'agent', component: () => import('../views/AgentView.vue'), meta: { title: 'Agent 运行时', group: '智能中枢' } },
        { path: 'eval', name: 'eval', component: () => import('../views/EvalView.vue'), meta: { title: 'RAG 评测中心', group: '智能中枢' } },
        { path: 'creation', name: 'creation', component: () => import('../views/CreationView.vue'), meta: { title: 'AI 创作工作台', group: '智能中枢' } },
        { path: 'learning', name: 'learning', component: () => import('../views/LearningView.vue'), meta: { title: '学习路径', group: '智能中枢' } },
        { path: 'tickets', name: 'tickets', component: () => import('../views/TicketsView.vue'), meta: { title: '工单与反馈', group: '协同与权限' } },
        { path: 'notifications', name: 'notifications', component: () => import('../views/NotificationsView.vue'), meta: { title: '消息中心', group: '协同与权限' } },
        { path: 'admin', name: 'admin', component: () => import('../views/AdminView.vue'), meta: { title: '用户与权限', group: '协同与权限' } },
        { path: 'taxonomy', name: 'taxonomy', component: () => import('../views/TaxonomyView.vue'), meta: { title: '标签与分类', group: '协同与权限' } },
        { path: 'api-keys', name: 'api-keys', component: () => import('../views/ApiKeysView.vue'), meta: { title: '开放 API', group: '协同与权限' } },
        { path: 'profile', name: 'profile', component: () => import('../views/ProfileView.vue'), meta: { title: '个人中心', group: '系统配置' } },
        { path: 'audit', name: 'audit', component: () => import('../views/AuditView.vue'), meta: { title: '审计日志', group: '系统配置' } },
        { path: 'settings', name: 'settings', component: () => import('../views/SettingsView.vue'), meta: { title: '系统配置', group: '系统配置' } },
        { path: 'workspace', name: 'workspace', component: () => import('../views/WorkspaceView.vue'), meta: { title: '多租户工作空间', group: '平台管理' } },
        { path: 'connectors', name: 'connectors', component: () => import('../views/ConnectorView.vue'), meta: { title: '数据源连接器', group: '平台管理' } },
        { path: 'lifecycle', name: 'lifecycle', component: () => import('../views/LifecycleView.vue'), meta: { title: '生命周期治理', group: '平台管理' } },
        { path: 'approval-flows', name: 'approval-flows', component: () => import('../views/ApprovalFlowView.vue'), meta: { title: '多级审批流', group: '平台管理' } },
        { path: 'compliance', name: 'compliance', component: () => import('../views/ComplianceView.vue'), meta: { title: '身份与合规', group: '平台管理' } },
        { path: 'config-lab', name: 'config-lab', component: () => import('../views/ConfigLabView.vue'), meta: { title: '配置与 A/B', group: '平台管理' } },
        { path: 'observability', name: 'observability', component: () => import('../views/ObservabilityView.vue'), meta: { title: '可观测性与成本', group: '平台管理' } },
        { path: 'graph-governance', name: 'graph-governance', component: () => import('../views/GraphGovernanceView.vue'), meta: { title: '图谱治理', group: '平台管理' } },
        { path: 'agent-templates', name: 'agent-templates', component: () => import('../views/AgentTemplatesView.vue'), meta: { title: 'Agent 模板', group: '平台管理' } },
        { path: 'integrations', name: 'integrations', component: () => import('../views/IntegrationsView.vue'), meta: { title: '生态集成', group: '平台管理' } },
        { path: 'backups', name: 'backups', component: () => import('../views/BackupView.vue'), meta: { title: '导入导出与备份', group: '平台管理' } },
        { path: 'templates-plugins', name: 'templates-plugins', component: () => import('../views/TemplatePluginView.vue'), meta: { title: '模板与插件', group: '平台管理' } },
        { path: 'production', name: 'production', component: () => import('../views/ProductionView.vue'), meta: { title: '生产化控制台', group: '平台管理' } },
        { path: 'growth', name: 'growth', component: () => import('../views/GrowthView.vue'), meta: { title: '增长与门户', group: '平台管理' } },
        { path: 'collab', name: 'collab', component: () => import('../views/CollabView.vue'), meta: { title: '协作与运营', group: '协同与权限' } },
        { path: 'share/:token', name: 'share', component: () => import('../views/ShareView.vue'), meta: { title: '分享的问答', public: true } },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.meta.public) return true
  if (to.path !== '/login' && to.path !== '/register' && !auth.token) {
    return { path: '/login' }
  }
  if ((to.path === '/login' || to.path === '/register') && auth.token) {
    return { path: '/knowledge' }
  }
  return true
})

export default router

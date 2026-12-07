<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { notificationApi } from '../api'
import { useAuthStore } from '../stores/auth'
import { useKnowledgeStore } from '../stores/knowledge'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const knowledge = useKnowledgeStore()
const unread = ref(0)

const title = computed(() => String(route.meta.title || 'Knowledge Hub'))

const groups = [
  {
    label: '知识管理',
    items: [
      { name: 'dashboard', label: '运营看板', icon: '▣' },
      { name: 'workbench', label: '我的工作台', icon: '⌂' },
      { name: 'knowledge', label: '文档管理', icon: '▤' },
      { name: 'review', label: '文档审核', icon: '✓' },
      { name: 'search', label: '全局搜索', icon: '⌕' },
      { name: 'knowledge-health', label: '知识运营', icon: '◍' },
      { name: 'chat', label: '智能问答', icon: '✦' },
      { name: 'multimodal', label: '多模态问答', icon: '▩' },
      { name: 'pipeline', label: '检索流水线', icon: '⇄' },
    ],
  },
  {
    label: '智能中枢',
    items: [
      { name: 'wiki', label: 'LLM Wiki', icon: '◈' },
      { name: 'graph', label: '知识图谱', icon: '⌘' },
      { name: 'agent', label: 'Agent 运行时', icon: '⚙' },
      { name: 'ai-platform', label: 'AI 平台配置', icon: '❖' },
      { name: 'eval', label: 'RAG 评测', icon: '◉' },
      { name: 'creation', label: 'AI 创作', icon: '✎' },
      { name: 'learning', label: '学习路径', icon: '⌁' },
    ],
  },
  {
    label: '协同与权限',
    items: [
      { name: 'tickets', label: '工单与反馈', icon: '☎' },
      { name: 'notifications', label: '消息中心', icon: '🔔' },
      { name: 'admin', label: '用户与权限', icon: '☷' },
      { name: 'taxonomy', label: '标签与分类', icon: '⌗' },
      { name: 'api-keys', label: '开放 API', icon: '⚿' },
      { name: 'collab', label: '协作与运营', icon: '◍' },
    ],
  },
  {
    label: '系统配置',
    items: [
      { name: 'profile', label: '个人中心', icon: '☺' },
      { name: 'audit', label: '审计日志', icon: '☵' },
      { name: 'settings', label: '系统配置', icon: '☰' },
    ],
  },
  {
    label: '平台管理',
    items: [
      { name: 'workspace', label: '工作空间', icon: '▦' },
      { name: 'connectors', label: '数据源连接器', icon: '⇥' },
      { name: 'lifecycle', label: '生命周期治理', icon: '⧗' },
      { name: 'approval-flows', label: '多级审批流', icon: '✓' },
      { name: 'compliance', label: '身份与合规', icon: '⛨' },
      { name: 'config-lab', label: '配置与 A/B', icon: '⚗' },
      { name: 'observability', label: '可观测与成本', icon: '◴' },
      { name: 'graph-governance', label: '图谱治理', icon: '⌘' },
      { name: 'agent-templates', label: 'Agent 模板', icon: '⚙' },
      { name: 'integrations', label: '生态集成', icon: '⊞' },
      { name: 'backups', label: '备份与恢复', icon: '▣' },
      { name: 'templates-plugins', label: '模板与插件', icon: '⊕' },
      { name: 'production', label: '生产化控制台', icon: '⛨' },
      { name: 'growth', label: '增长与门户', icon: '◈' },
    ],
  },
]

async function refreshUnread() {
  try {
    unread.value = (await notificationApi.unreadCount()).count
  } catch {
    unread.value = 0
  }
}

onMounted(() => {
  knowledge.loadBases()
  if (!auth.user) auth.fetchMe()
  refreshUnread()
})

watch(() => route.path, refreshUnread)

function logout() {
  auth.logout()
  router.push('/login')
}

function onBaseChange(event: Event) {
  const value = Number((event.target as HTMLSelectElement).value)
  knowledge.setBase(value || null)
}
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="logo">✦</div>
        <div class="brand-text">
          <strong>Knowledge Hub</strong>
          <span>企业级 AI 知识中台</span>
        </div>
      </div>

      <div class="base-select">
        <select :value="knowledge.currentBaseId ?? ''" @change="onBaseChange">
          <option value="">全部知识库</option>
          <option v-for="base in knowledge.bases" :key="base.id" :value="base.id">
            {{ base.name }}
          </option>
        </select>
      </div>

      <nav>
        <div v-for="group in groups" :key="group.label" class="nav-group">
          <div class="nav-label">{{ group.label }}</div>
          <router-link
            v-for="item in group.items"
            :key="item.name"
            :to="{ name: item.name }"
            class="nav-item"
            :class="{ active: route.name === item.name }"
          >
            <span class="nav-icon">{{ item.icon }}</span>
            <span>{{ item.label }}</span>
          </router-link>
        </div>
      </nav>

      <div class="side-foot">V2.0 · Enterprise RAG</div>
    </aside>

    <main class="main">
      <header class="topbar">
        <div>
          <h2>{{ title }}</h2>
          <span>Advanced RAG + LLM Wiki</span>
        </div>
        <div class="row">
          <span class="version">V2.0 · Enterprise RAG</span>
          <router-link to="/notifications" class="bell">🔔<span v-if="unread" class="badge">{{ unread }}</span></router-link>
          <button class="logout" @click="logout">退出登录</button>
        </div>
      </header>
      <section class="content">
        <router-view />
      </section>
    </main>
  </div>
</template>

<style scoped>
.shell { display: flex; min-height: 100vh; }
.sidebar {
  width: 212px; flex: 0 0 212px; background: var(--sidebar); color: #fff;
  display: flex; flex-direction: column; padding: 20px 12px; position: sticky; top: 0; height: 100vh;
}
.brand { display: flex; align-items: center; gap: 10px; padding: 0 8px 18px; }
.logo {
  width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center;
  background: linear-gradient(135deg, #4f7cff, #8b5cf6); font-size: 18px;
}
.brand-text { display: flex; flex-direction: column; line-height: 1.35; }
.brand-text strong { font-size: 14px; }
.brand-text span { color: var(--sidebar-text); font-size: 10px; }
.base-select { padding: 0 4px 18px; }
.base-select select {
  width: 100%; background: var(--sidebar-soft); color: #dbe4f0;
  border: 1px solid #2a3343; border-radius: 7px; padding: 8px; font-size: 12px; outline: none;
}
nav { flex: 1; overflow-y: auto; }
.nav-group { margin-bottom: 18px; }
.nav-label { color: #64748b; font-size: 10px; letter-spacing: .08em; padding: 0 12px 6px; }
.nav-item {
  display: flex; align-items: center; gap: 10px; padding: 9px 12px; border-radius: 7px;
  color: var(--sidebar-text); font-size: 13px; margin-bottom: 2px;
}
.nav-item:hover { background: rgba(255,255,255,.04); color: #fff; }
.nav-item.active { background: #23304a; color: #8fb6ff; font-weight: 600; }
.nav-icon { width: 16px; text-align: center; font-size: 14px; }
.side-foot { color: #4b5563; font-size: 10px; padding: 12px; border-top: 1px solid #1f2632; }
.main { flex: 1; min-width: 0; }
.topbar {
  height: 66px; background: #fff; border-bottom: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between; padding: 0 28px;
}
.topbar h2 { margin: 0 0 2px; font-size: 16px; font-weight: 650; }
.topbar span { color: var(--muted); font-size: 11px; }
.version { color: #059669; background: #ecfdf5; border-radius: 999px; padding: 4px 10px; font-size: 11px; }
.logout { border: 1px solid var(--border); background: #fff; border-radius: 7px; padding: 6px 12px; cursor: pointer; font-size: 12px; }
.bell { position: relative; font-size: 16px; padding: 4px 6px; }
.bell .badge { position: absolute; top: -4px; right: -6px; background: var(--red); color: #fff; border-radius: 999px; min-width: 16px; height: 16px; display: grid; place-items: center; font-size: 10px; }
.content { padding: 24px 28px 40px; }
</style>

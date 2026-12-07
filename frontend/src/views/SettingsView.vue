<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { settingsApi } from '../api'
import { useAuthStore } from '../stores/auth'
import type { RuntimeSettings } from '../types'

const auth = useAuthStore()
const settings = ref<RuntimeSettings | null>(null)
const health = ref<Record<string, string>>({})

onMounted(async () => {
  settings.value = await settingsApi.runtime()
  health.value = await settingsApi.health()
})

const healthLabel: Record<string, string> = {
  database: '数据库',
  redis: 'Redis / 缓存',
  celery: '任务队列',
  elasticsearch: '关键词检索',
  vector: '向量引擎',
  object_storage: '对象存储',
  graph: '图数据库',
  agent: 'Agent 编排',
}
</script>

<template>
  <div>
    <PageHeader title="系统配置" subtitle="查看当前环境的模型、检索与存储参数" />
    <div class="card section">
      <div class="section-title">当前账号</div>
      <div class="section-sub">身份与账户信息用于 ACL 与 RBAC 权限判定</div>
      <div class="account">
        <div class="avatar">{{ (auth.user?.display_name || 'D').slice(0, 1).toUpperCase() }}</div>
        <div>
          <strong>{{ auth.user?.display_name || auth.user?.email }}</strong>
          <p>{{ auth.user?.email }} · 角色 {{ auth.user?.role }} · 租户 demo-tenant</p>
        </div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">运行环境</div>
      <div class="section-sub">以下配置来自后端 .env，修改后重启 api 服务生效</div>
      <div class="grid grid-2 info">
        <div><span>应用名称</span><strong>{{ settings?.app_name }}</strong></div>
        <div><span>运行环境</span><strong>{{ settings?.environment }}</strong></div>
        <div><span>存储方式</span><strong>{{ settings?.storage_backend }}</strong></div>
        <div><span>演示数据种子</span><strong>{{ settings?.demo_seed ? '已开启' : '已关闭' }}</strong></div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">模型与检索</div>
      <div class="section-sub">Embedding、Reranker 与生成模型决定问答质量</div>
      <div class="grid grid-2 info">
        <div><span>Embedding Provider</span><strong>{{ settings?.embedding_provider }}</strong></div>
        <div><span>Embedding 模型</span><strong>{{ settings?.embedding_model }}</strong></div>
        <div><span>Reranker</span><strong>{{ settings?.reranker_provider }} / {{ settings?.reranker_model }}</strong></div>
        <div><span>LLM</span><strong>{{ settings?.llm_provider }} / {{ settings?.llm_model }}</strong></div>
        <div><span>混合检索</span><strong>{{ settings?.lexical_backend }} + {{ settings?.vector_backend }}</strong></div>
        <div><span>Top-K / RRF-k</span><strong>{{ settings?.top_k }} / {{ settings?.rrf_k }}</strong></div>
        <div><span>分块大小</span><strong>父 {{ settings?.chunk_size }} / 子 {{ settings?.child_chunk_size }} 字</strong></div>
        <div><span>Agent 编排</span><strong>{{ settings?.langgraph ? 'LangGraph' : '顺序执行' }} · {{ settings?.langsmith ? 'LangSmith 追踪' : '本地追踪' }}</strong></div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">服务健康状态</div>
      <div class="section-sub">接口 /settings/health 的实时返回</div>
      <div class="grid grid-4">
        <div v-for="(value, key) in health" :key="key" class="health">
          <span>{{ healthLabel[key] || key }}</span>
          <strong>{{ value }}</strong>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.account { display: flex; align-items: center; gap: 14px; margin-top: 14px; }
.avatar { width: 42px; height: 42px; border-radius: 10px; background: #eff6ff; color: var(--primary); display: grid; place-items: center; font-weight: 700; }
.account strong { font-size: 14px; }
.account p { color: var(--muted); font-size: 12px; margin: 4px 0 0; }
.info > div { display: flex; flex-direction: column; gap: 6px; padding: 12px; background: #f8fafc; border-radius: 8px; }
.info span { color: var(--muted); font-size: 11px; }
.info strong { font-size: 13px; font-weight: 600; }
.health { display: flex; flex-direction: column; gap: 6px; padding: 12px; border: 1px solid var(--border); border-radius: 8px; }
.health span { color: var(--muted); font-size: 11px; }
.health strong { color: #059669; font-size: 13px; }
</style>

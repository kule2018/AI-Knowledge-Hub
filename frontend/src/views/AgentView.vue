<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { agentApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { AgentRun, ToolItem } from '../types'

const knowledge = useKnowledgeStore()
const message = ref('')
const runs = ref<AgentRun[]>([])
const selected = ref<AgentRun | null>(null)
const checkpoints = ref<any[]>([])
const tools = ref<ToolItem[]>([])
const toolForm = ref({ name: '', description: '', endpoint: '' })
const loading = ref(false)
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  runs.value = await agentApi.runs()
  tools.value = await agentApi.tools()
  if (!selected.value && runs.value.length) await select(runs.value[0])
}

async function select(run: AgentRun) {
  selected.value = run
  checkpoints.value = await agentApi.checkpoints(run.id)
}

async function send() {
  if (!message.value.trim() || loading.value) return
  loading.value = true
  try {
    const run = await agentApi.run(message.value, knowledge.currentBaseId)
    message.value = ''
    await load()
    await select(run)
    notify(run.status === 'awaiting_approval' ? '已暂停，等待人工审批' : '运行完成')
  } finally {
    loading.value = false
  }
}

async function approve(run: AgentRun, approved: boolean) {
  const result = await agentApi.approve(run.id, approved)
  await load()
  await select(result)
  notify(approved ? '审批通过，工具已执行' : '已拒绝该操作')
}

async function registerTool() {
  if (!toolForm.value.name || !toolForm.value.endpoint) return
  await agentApi.registerTool(toolForm.value)
  toolForm.value = { name: '', description: '', endpoint: '' }
  tools.value = await agentApi.tools()
  notify('MCP 工具已注册')
}

function statusTag(status: string) {
  if (status === 'completed') return 'tag tag-green'
  if (status === 'awaiting_approval') return 'tag tag-amber'
  if (status === 'rejected' || status === 'failed') return 'tag tag-red'
  return 'tag'
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="Agent 运行时" subtitle="LangGraph 多 Agent 编排、多知识源路由、MCP 工具、Checkpoint 与 HITL" />

    <div class="agent-grid">
      <div class="card section">
        <div class="section-title">发起运行</div>
        <div class="section-sub">当前知识库：{{ knowledge.currentName() }}</div>
        <textarea v-model="message" class="textarea" placeholder="例如：检索年假规则，并生成一页 Wiki 说明" />
        <button class="btn btn-primary send" :disabled="loading" @click="send">
          {{ loading ? '运行中…' : '运行 Agent' }}
        </button>
        <div class="section-title history-title">运行记录</div>
        <button v-for="run in runs" :key="run.id" class="run-item" :class="{ active: run.id === selected?.id }" @click="select(run)">
          <div class="row-between">
            <strong>#{{ run.id }} {{ run.message.slice(0, 20) }}</strong>
            <span :class="statusTag(run.status)">{{ run.status }}</span>
          </div>
          <span class="route">路由：{{ run.route || '-' }} · {{ run.created_at.slice(11, 19) }}</span>
        </button>
        <div v-if="!runs.length" class="empty">暂无运行记录</div>
      </div>

      <div class="card section">
        <template v-if="selected">
          <div class="row-between">
            <div>
              <div class="section-title">运行结果 #{{ selected.id }}</div>
              <div class="section-sub">Thread {{ selected.thread_id }} · 路由 {{ selected.route }}</div>
            </div>
            <span :class="statusTag(selected.status)">{{ selected.status }}</span>
          </div>
          <div v-if="selected.pending && selected.status === 'awaiting_approval'" class="approval">
            <strong>人工审批请求</strong>
            <p>{{ selected.pending.preview }}</p>
            <div class="row">
              <button class="btn btn-primary btn-sm" @click="approve(selected, true)">通过</button>
              <button class="btn btn-sm btn-danger" @click="approve(selected, false)">拒绝</button>
            </div>
          </div>
          <div class="answer">{{ selected.output?.answer || '暂无回答' }}</div>
          <div v-if="selected.output?.sources" class="chip-line">
            <span v-for="source in selected.output.sources" :key="source.chunk_id" class="chip">{{ source.doc_name }}</span>
          </div>
          <div class="section-title checkpoint-title">Checkpoints（{{ checkpoints.length }}）</div>
          <div v-for="item in checkpoints" :key="item.id" class="checkpoint">
            <span class="tag tag-gray">{{ item.node }}</span>
            <span class="mono">{{ JSON.stringify(item.state).slice(0, 110) }}</span>
          </div>
        </template>
        <div v-else class="empty">选择一个运行记录查看结果</div>
      </div>

      <div class="card section tool-panel">
        <div class="section-title">工具注册中心（MCP）</div>
        <div class="section-sub">内置工具 + 外部 HTTP MCP 工具</div>
        <div v-for="tool in tools" :key="tool.name" class="tool">
          <div class="row-between">
            <strong>{{ tool.name }}</strong>
            <span :class="tool.requires_approval ? 'tag tag-amber' : 'tag tag-green'">
              {{ tool.requires_approval ? '需审批' : '自动' }}
            </span>
          </div>
          <p>{{ tool.description }}</p>
          <span class="route">来源：{{ tool.source }}</span>
        </div>
        <div class="register">
          <input v-model="toolForm.name" class="input" placeholder="工具名称" />
          <input v-model="toolForm.description" class="input" placeholder="工具描述" />
          <input v-model="toolForm.endpoint" class="input" placeholder="MCP HTTP Endpoint" />
          <button class="btn" @click="registerTool">注册工具</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.agent-grid { display: grid; grid-template-columns: minmax(260px, 1fr) minmax(0, 1.5fr); gap: 16px; align-items: start; }
.agent-grid .section { margin-top: 0; }
.tool-panel { grid-column: 1 / -1; }
.send { width: 100%; margin-top: 12px; }
.history-title { margin-top: 22px; }
.run-item { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 9px 11px; margin-bottom: 7px; cursor: pointer; }
.run-item:hover, .run-item.active { border-color: #bfdbfe; background: #eff6ff; }
.run-item strong { font-size: 12px; }
.route { color: var(--muted); font-size: 11px; }
.approval { background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 12px; margin: 14px 0; font-size: 12px; }
.approval p { margin: 6px 0 10px; color: #92400e; }
.answer { white-space: pre-wrap; line-height: 1.75; background: #f8fafc; border-radius: 8px; padding: 16px; }
.chip-line { margin-top: 10px; }
.checkpoint-title { margin: 18px 0 8px; }
.checkpoint { display: flex; gap: 8px; align-items: center; font-size: 11px; color: #64748b; padding: 5px 0; border-bottom: 1px solid #f1f5f9; }
.checkpoint .mono { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tool { border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; }
.tool strong { font-size: 12px; }
.tool p { color: var(--muted); font-size: 11px; margin: 5px 0; }
.register { display: grid; grid-template-columns: repeat(3, 1fr) auto; gap: 8px; margin-top: 14px; }
@media (max-width: 1000px) { .agent-grid { grid-template-columns: 1fr; } .register { grid-template-columns: 1fr; } }
</style>

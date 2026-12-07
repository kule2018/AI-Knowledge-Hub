<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { aiPlatformApi } from '../api'
import type { AiModel, FunctionTool, McpServer, McpTool, PromptTemplate } from '../types'

const tab = ref<'models' | 'prompts' | 'functions' | 'mcp'>('models')
const models = ref<AiModel[]>([])
const prompts = ref<PromptTemplate[]>([])
const tools = ref<FunctionTool[]>([])
const servers = ref<McpServer[]>([])
const mcpTools = ref<McpTool[]>([])
const toast = ref('')

const modelForm = ref({
  name: '', provider: 'openai', base_url: 'https://api.openai.com/v1', api_key: '',
  model: 'gpt-4o-mini', purpose: 'chat', max_tokens: 2048, temperature: 0.2, is_default: false,
})
const promptForm = ref({
  key: '', name: '', category: 'general', system_prompt: '', user_prompt: '', variables: '',
})
const toolForm = ref({
  name: '', description: '', endpoint: '', method: 'POST', parameters: '{}', requires_approval: false,
})
const mcpForm = ref({ name: '', url: '', transport: 'http', auth_token: '' })
const testResult = ref('')
const callArgs = ref('{}')
const promptVars = ref('{}')
const promptResult = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2800)
}

async function load() {
  const [m, p, t, s, mt] = await Promise.all([
    aiPlatformApi.models(), aiPlatformApi.prompts(), aiPlatformApi.functions(),
    aiPlatformApi.mcpServers(), aiPlatformApi.mcpTools(),
  ])
  models.value = m; prompts.value = p; tools.value = t; servers.value = s; mcpTools.value = mt
}

async function createModel() {
  if (!modelForm.value.name || !modelForm.value.model) return
  await aiPlatformApi.createModel({
    ...modelForm.value,
    capabilities: modelForm.value.purpose === 'vision' ? ['vision'] : [],
  })
  modelForm.value.name = ''
  await load()
  notify('模型配置已创建')
}

async function testModel(row: AiModel) {
  const res = await aiPlatformApi.testModel({ model_id: row.id, purpose: row.purpose })
  testResult.value = `${res.demo ? '[演示模式] ' : ''}${res.provider}/${res.model}\n${res.answer}`
}

async function createPrompt() {
  if (!promptForm.value.key) return
  await aiPlatformApi.createPrompt({
    ...promptForm.value,
    variables: promptForm.value.variables.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
  })
  promptForm.value = { key: '', name: '', category: 'general', system_prompt: '', user_prompt: '', variables: '' }
  await load()
  notify('Prompt 模板已创建')
}

async function publish(id: number) {
  await aiPlatformApi.publishPrompt(id)
  await load()
  notify('模板已发布为新版本')
}

async function runPrompt(row: PromptTemplate) {
  try {
    const res = await aiPlatformApi.runPrompt(row.id, { variables: JSON.parse(promptVars.value || '{}') })
    promptResult.value = res.answer
  } catch (e: any) {
    notify(e.message || '参数格式错误')
  }
}

async function createTool() {
  if (!toolForm.value.name) return
  await aiPlatformApi.createFunction({
    ...toolForm.value,
    parameters: JSON.parse(toolForm.value.parameters || '{}'),
    source: 'http',
  })
  toolForm.value = { name: '', description: '', endpoint: '', method: 'POST', parameters: '{}', requires_approval: false }
  await load()
  notify('Function 工具已创建')
}

async function invokeTool(row: FunctionTool) {
  if (!row.id) return
  try {
    const res = await aiPlatformApi.invokeFunction(row.id, JSON.parse(callArgs.value || '{}'))
    testResult.value = JSON.stringify(res, null, 2)
  } catch (e: any) {
    notify(e.message || '调用失败')
  }
}

async function createMcp() {
  if (!mcpForm.value.name) return
  await aiPlatformApi.createMcp(mcpForm.value)
  mcpForm.value = { name: '', url: '', transport: 'http', auth_token: '' }
  await load()
  notify('MCP 服务器已添加')
}

async function syncMcp(id: number) {
  try {
    const res = await aiPlatformApi.syncMcp(id)
    await load()
    notify(`同步成功，发现 ${res.tools} 个工具`)
  } catch (e: any) {
    notify(e.message || '连接失败')
  }
}

async function callMcp(row: McpTool) {
  try {
    const res = await aiPlatformApi.callMcp(row.name, JSON.parse(callArgs.value || '{}'))
    testResult.value = JSON.stringify(res, null, 2)
  } catch (e: any) {
    notify(e.message || '调用失败')
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="AI 平台配置" subtitle="模型配置、Prompt 模板、Function 工具与 MCP 服务统一管理" />

    <div class="tabs">
      <button class="btn" :class="{ 'btn-primary': tab === 'models' }" @click="tab = 'models'">AI 模型配置</button>
      <button class="btn" :class="{ 'btn-primary': tab === 'prompts' }" @click="tab = 'prompts'">Prompt 模板</button>
      <button class="btn" :class="{ 'btn-primary': tab === 'functions' }" @click="tab = 'functions'">Function 工具</button>
      <button class="btn" :class="{ 'btn-primary': tab === 'mcp' }" @click="tab = 'mcp'">MCP</button>
    </div>

    <!-- AI 模型 -->
    <div v-if="tab === 'models'" class="grid grid-2">
      <div class="card section">
        <div class="section-title">新增模型</div>
        <div class="section-sub">密钥加密存储，支持多模型按用途切换</div>
        <div class="field"><label>显示名称</label><input v-model="modelForm.name" class="input" placeholder="例如：GPT-4o Mini" /></div>
        <div class="field"><label>协议</label>
          <select v-model="modelForm.provider" class="select">
            <option value="openai">OpenAI 兼容</option><option value="anthropic">Anthropic</option>
            <option value="qwen">通义千问</option><option value="deepseek">DeepSeek</option><option value="ollama">Ollama</option>
          </select>
        </div>
        <div class="field"><label>Base URL</label><input v-model="modelForm.base_url" class="input" /></div>
        <div class="field"><label>API Key</label><input v-model="modelForm.api_key" class="input" type="password" /></div>
        <div class="field"><label>模型 ID</label><input v-model="modelForm.model" class="input" placeholder="gpt-4o-mini" /></div>
        <div class="row">
          <div class="field" style="flex:1"><label>用途</label>
            <select v-model="modelForm.purpose" class="select">
              <option value="chat">对话</option><option value="vision">视觉</option>
              <option value="embedding">向量化</option><option value="rerank">重排</option>
            </select>
          </div>
          <div class="field" style="flex:1"><label>最大 Token</label><input v-model.number="modelForm.max_tokens" class="input" type="number" /></div>
        </div>
        <label class="check"><input v-model="modelForm.is_default" type="checkbox" /> 设为默认</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createModel">保存模型</button>
      </div>
      <div class="card section">
        <div class="section-title">模型列表</div>
        <div v-for="m in models" :key="m.id" class="item">
          <div class="row-between">
            <strong>{{ m.name }}</strong>
            <div class="row">
              <span v-if="m.is_default" class="tag tag-green">默认</span>
              <span :class="m.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ m.purpose }}</span>
            </div>
          </div>
          <div class="meta">{{ m.provider }} · {{ m.model }} · {{ m.base_url }}</div>
          <button class="btn btn-sm" style="margin-top:8px" @click="testModel(m)">测试连接</button>
        </div>
        <div v-if="!models.length" class="empty">暂无模型配置</div>
      </div>
    </div>

    <!-- Prompt -->
    <div v-if="tab === 'prompts'" class="grid grid-2">
      <div class="card section">
        <div class="section-title">新建 Prompt 模板</div>
        <div class="field"><label>标识 key</label><input v-model="promptForm.key" class="input" placeholder="rag_answer" /></div>
        <div class="field"><label>名称</label><input v-model="promptForm.name" class="input" /></div>
        <div class="field"><label>System Prompt（支持 &#123;&#123;变量&#125;&#125;）</label><textarea v-model="promptForm.system_prompt" class="textarea" rows="4" /></div>
        <div class="field"><label>User Prompt</label><textarea v-model="promptForm.user_prompt" class="textarea" rows="3" /></div>
        <div class="field"><label>变量列表（逗号分隔）</label><input v-model="promptForm.variables" class="input" placeholder="question, context" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createPrompt">创建模板</button>
      </div>
      <div class="card section">
        <div class="section-title">模板列表</div>
        <div v-for="p in prompts" :key="p.id" class="item">
          <div class="row-between">
            <strong>{{ p.name || p.key }}</strong>
            <span :class="p.status === 'published' ? 'tag tag-green' : 'tag tag-amber'">{{ p.status }} v{{ p.version }}</span>
          </div>
          <div class="meta">{{ p.category }} · 变量：{{ p.variables?.join(', ') || '-' }}</div>
          <div class="row" style="margin-top:8px">
            <button v-if="p.status !== 'published'" class="btn btn-sm" @click="publish(p.id)">发布</button>
            <button class="btn btn-sm btn-primary" @click="runPrompt(p)">运行测试</button>
          </div>
        </div>
        <div v-if="!prompts.length" class="empty">暂无模板</div>
        <div class="field" style="margin-top:14px"><label>测试变量（JSON）</label><input v-model="promptVars" class="input" /></div>
        <pre v-if="promptResult" class="result">{{ promptResult }}</pre>
      </div>
    </div>

    <!-- Function -->
    <div v-if="tab === 'functions'" class="grid grid-2">
      <div class="card section">
        <div class="section-title">注册 Function 工具</div>
        <div class="field"><label>工具名</label><input v-model="toolForm.name" class="input" placeholder="get_weather" /></div>
        <div class="field"><label>描述</label><input v-model="toolForm.description" class="input" /></div>
        <div class="field"><label>Endpoint</label><input v-model="toolForm.endpoint" class="input" placeholder="https://api.example.com/tool" /></div>
        <div class="row">
          <div class="field" style="flex:1"><label>方法</label>
            <select v-model="toolForm.method" class="select"><option>POST</option><option>GET</option></select>
          </div>
          <div class="field" style="flex:1"><label>参数 Schema（JSON）</label><input v-model="toolForm.parameters" class="input" /></div>
        </div>
        <label class="check"><input v-model="toolForm.requires_approval" type="checkbox" /> 写操作需审批</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createTool">注册工具</button>
      </div>
      <div class="card section">
        <div class="section-title">工具列表</div>
        <div v-for="t in tools" :key="t.name" class="item">
          <div class="row-between"><strong>{{ t.name }}</strong><span class="tag">{{ t.source }}</span></div>
          <div class="meta">{{ t.description }}</div>
          <div class="meta" v-if="t.endpoint">{{ t.method }} {{ t.endpoint }}</div>
          <button v-if="t.id" class="btn btn-sm" style="margin-top:8px" @click="invokeTool(t)">调用测试</button>
        </div>
        <div class="field" style="margin-top:14px"><label>调用参数（JSON）</label><input v-model="callArgs" class="input" /></div>
      </div>
    </div>

    <!-- MCP -->
    <div v-if="tab === 'mcp'" class="grid grid-2">
      <div class="card section">
        <div class="section-title">添加 MCP 服务器</div>
        <div class="section-sub">标准 JSON-RPC：initialize / tools/list / tools/call</div>
        <div class="field"><label>名称</label><input v-model="mcpForm.name" class="input" placeholder="filesystem" /></div>
        <div class="field"><label>服务地址</label><input v-model="mcpForm.url" class="input" placeholder="http://localhost:3000/mcp" /></div>
        <div class="field"><label>传输协议</label>
          <select v-model="mcpForm.transport" class="select"><option value="http">HTTP</option><option value="sse">SSE</option></select>
        </div>
        <div class="field"><label>认证令牌</label><input v-model="mcpForm.auth_token" class="input" type="password" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createMcp">添加服务器</button>
      </div>
      <div class="card section">
        <div class="section-title">MCP 服务器</div>
        <div v-for="s in servers" :key="s.id" class="item">
          <div class="row-between">
            <strong>{{ s.name }}</strong>
            <span :class="s.status === 'connected' ? 'tag tag-green' : s.status === 'error' ? 'tag tag-red' : 'tag tag-gray'">{{ s.status }}</span>
          </div>
          <div class="meta">{{ s.url }} · {{ s.tools }} 个工具</div>
          <div v-if="s.error" class="error-text">{{ s.error }}</div>
          <button class="btn btn-sm" style="margin-top:8px" @click="syncMcp(s.id)">同步工具</button>
        </div>
        <div v-if="!servers.length" class="empty">暂无 MCP 服务器</div>
        <div class="section-title" style="margin-top:16px">已发现工具</div>
        <button v-for="t in mcpTools" :key="t.id" class="item clickable" style="width:100%;text-align:left" @click="callMcp(t)">
          <strong>{{ t.name }}</strong><div class="meta">{{ t.description }}</div>
        </button>
        <div v-if="!mcpTools.length" class="empty">同步服务器后显示工具</div>
      </div>
    </div>

    <div v-if="testResult" class="card section">
      <div class="section-title">测试结果</div>
      <pre class="result">{{ testResult }}</pre>
    </div>
  </div>
</template>

<style scoped>
.tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.item { border: 1px solid var(--border); border-radius: 8px; padding: 11px 13px; margin-bottom: 9px; font-size: 12px; background: #fff; }
.item strong { font-size: 13px; }
.meta { color: var(--muted); font-size: 11px; margin-top: 5px; }
.check { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; margin-top: 10px; }
.result { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 14px; white-space: pre-wrap; font-size: 12px; line-height: 1.7; max-height: 320px; overflow-y: auto; }
</style>

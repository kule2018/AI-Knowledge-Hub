<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { AgentSchedule, AgentTemplate } from '../types'

const templates = ref<AgentTemplate[]>([])
const schedules = ref<AgentSchedule[]>([])
const toast = ref('')
const templateForm = ref({ name: '', description: '', config: '{"tools":["rag_query"],"max_steps":5}', is_public: false })
const scheduleForm = ref({ template_id: 0, cron: '0 9 * * *', enabled: true })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  templates.value = await enterpriseApi.agentTemplates()
  schedules.value = await enterpriseApi.agentSchedules()
  if (!scheduleForm.value.template_id && templates.value.length) scheduleForm.value.template_id = templates.value[0].id
}

async function createTemplate() {
  if (!templateForm.value.name.trim()) return
  let config = {}
  try { config = JSON.parse(templateForm.value.config) } catch { notify('配置 JSON 格式错误'); return }
  await enterpriseApi.createTemplate({ name: templateForm.value.name, description: templateForm.value.description, config, is_public: templateForm.value.is_public })
  templateForm.value.name = ''
  await load()
  notify('Agent 模板已创建')
}

async function createSchedule() {
  if (!scheduleForm.value.template_id) return
  await enterpriseApi.createSchedule(scheduleForm.value)
  await load()
  notify('定时任务已创建')
}

function templateName(id: number) {
  return templates.value.find((t) => t.id === id)?.name || `#${id}`
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="Agent 模板与定时运行" subtitle="封装可复用 Agent 能力，按 Cron 定时或事件触发执行" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建 Agent 模板</div>
        <div class="section-sub">声明工具权限范围与最大执行步数</div>
        <div class="field"><label>名称</label><input v-model="templateForm.name" class="input" placeholder="例如：每日知识巡检" /></div>
        <div class="field"><label>描述</label><input v-model="templateForm.description" class="input" placeholder="模板用途说明" /></div>
        <div class="field"><label>配置（JSON）</label><textarea v-model="templateForm.config" class="textarea" rows="4" /></div>
        <label class="check"><input v-model="templateForm.is_public" type="checkbox" /> 跨工作空间公开</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createTemplate">创建模板</button>
      </div>

      <div class="card section">
        <div class="section-title">创建定时任务</div>
        <div class="section-sub">Cron 示例：0 9 * * * 表示每天 09:00</div>
        <div class="field"><label>模板</label>
          <select v-model.number="scheduleForm.template_id" class="select"><option v-for="t in templates" :key="t.id" :value="t.id">{{ t.name }}</option></select>
        </div>
        <div class="field"><label>Cron 表达式</label><input v-model="scheduleForm.cron" class="input" /></div>
        <label class="check"><input v-model="scheduleForm.enabled" type="checkbox" /> 启用任务</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createSchedule">创建任务</button>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">Agent 模板</div>
      <table>
        <thead><tr><th>名称</th><th>描述</th><th>配置</th><th>可见性</th></tr></thead>
        <tbody>
          <tr v-for="t in templates" :key="t.id">
            <td><strong>{{ t.name }}</strong></td><td>{{ t.description || '-' }}</td>
            <td class="mono" style="font-size:11px">{{ JSON.stringify(t.config) }}</td>
            <td><span :class="t.is_public ? 'tag tag-green' : 'tag tag-gray'">{{ t.is_public ? '公开' : '私有' }}</span></td>
          </tr>
          <tr v-if="!templates.length"><td colspan="4" class="empty">暂无模板</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="section-title">定时任务</div>
      <table>
        <thead><tr><th>模板</th><th>Cron</th><th>状态</th><th>上次运行</th></tr></thead>
        <tbody>
          <tr v-for="s in schedules" :key="s.id">
            <td>{{ templateName(s.template_id) }}</td><td class="mono">{{ s.cron }}</td>
            <td><span :class="s.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ s.enabled ? '启用' : '停用' }}</span></td>
            <td>{{ s.last_run_at?.slice(0, 16).replace('T', ' ') || '尚未运行' }}</td>
          </tr>
          <tr v-if="!schedules.length"><td colspan="4" class="empty">暂无定时任务</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.check { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
</style>

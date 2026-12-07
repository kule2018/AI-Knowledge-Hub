<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { Connector, ConnectorLog } from '../types'

const connectors = ref<Connector[]>([])
const logs = ref<ConnectorLog[]>([])
const selectedId = ref(0)
const toast = ref('')
const form = ref({ name: '', type: 'web', config: '{}', sync_interval_minutes: 60 })

const TYPES = [
  { value: 'web', label: '网页抓取' },
  { value: 'local', label: '本地目录' },
  { value: 's3', label: 'S3 对象存储' },
  { value: 'feishu', label: '飞书' },
  { value: 'wecom', label: '企业微信' },
  { value: 'dingtalk', label: '钉钉' },
  { value: 'confluence', label: 'Confluence' },
  { value: 'notion', label: 'Notion' },
  { value: 'sharepoint', label: 'SharePoint' },
]

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  connectors.value = await enterpriseApi.connectors()
  if (!selectedId.value && connectors.value.length) selectedId.value = connectors.value[0].id
  if (selectedId.value) await loadLogs()
}

async function loadLogs() {
  logs.value = await enterpriseApi.connectorLogs(selectedId.value)
}

async function create() {
  if (!form.value.name.trim()) return
  let config = {}
  try { config = JSON.parse(form.value.config || '{}') } catch { notify('配置 JSON 格式错误'); return }
  await enterpriseApi.createConnector({ name: form.value.name, type: form.value.type, config, sync_interval_minutes: form.value.sync_interval_minutes })
  form.value = { name: '', type: 'web', config: '{}', sync_interval_minutes: 60 }
  await load()
  notify('连接器已创建')
}

async function sync(id: number) {
  const result: any = await enterpriseApi.syncConnector(id)
  notify(`同步完成：新增 ${result.added} · 更新 ${result.updated} · 失败 ${result.failed}`)
  await load()
}

async function remove(id: number) {
  await enterpriseApi.deleteConnector(id)
  if (selectedId.value === id) selectedId.value = 0
  await load()
  notify('连接器已删除')
}

function typeLabel(type: string) {
  return TYPES.find((t) => t.value === type)?.label || type
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="数据源连接器" subtitle="接入外部知识源，支持定时增量同步与失败重试" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">新建连接器</div>
        <div class="section-sub">Web / S3 / 本地目录可立即同步，SaaS 类型记录配置待凭证接入</div>
        <div class="field"><label>名称</label><input v-model="form.name" class="input" placeholder="例如：产品文档站点" /></div>
        <div class="field"><label>类型</label>
          <select v-model="form.type" class="select"><option v-for="t in TYPES" :key="t.value" :value="t.value">{{ t.label }}</option></select>
        </div>
        <div class="field"><label>同步间隔（分钟）</label><input v-model.number="form.sync_interval_minutes" class="input" type="number" min="5" /></div>
        <div class="field"><label>连接配置（JSON）</label><textarea v-model="form.config" class="textarea" rows="4" placeholder='{"url": "https://example.com/docs"}' /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="create">创建连接器</button>
      </div>

      <div class="card section">
        <div class="section-title">同步日志</div>
        <div class="section-sub">{{ connectors.find(c => c.id === selectedId)?.name || '选择一个连接器' }}</div>
        <table>
          <thead><tr><th>时间</th><th>状态</th><th>新增</th><th>更新</th><th>失败</th><th>说明</th></tr></thead>
          <tbody>
            <tr v-for="log in logs" :key="log.id">
              <td>{{ log.created_at?.slice(0, 16).replace('T', ' ') }}</td>
              <td><span :class="log.status === 'success' ? 'tag tag-green' : 'tag tag-red'">{{ log.status }}</span></td>
              <td>{{ log.added }}</td><td>{{ log.updated }}</td><td>{{ log.failed }}</td>
              <td>{{ log.message || '-' }}</td>
            </tr>
            <tr v-if="!logs.length"><td colspan="6" class="empty">暂无同步记录</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">连接器列表</div>
      <table>
        <thead><tr><th>名称</th><th>类型</th><th>状态</th><th>间隔</th><th>上次同步</th><th>下次同步</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="c in connectors" :key="c.id" :class="{ clickable: true }" @click="selectedId = c.id; loadLogs()">
            <td><strong>{{ c.name }}</strong></td><td>{{ typeLabel(c.type) }}</td>
            <td><span :class="c.status === 'active' ? 'tag tag-green' : 'tag tag-amber'">{{ c.status }}</span></td>
            <td>{{ c.sync_interval_minutes }} 分钟</td>
            <td>{{ c.last_sync_at?.slice(0, 16).replace('T', ' ') || '从未' }}</td>
            <td>{{ c.next_sync_at?.slice(0, 16).replace('T', ' ') || '-' }}</td>
            <td>
              <button class="btn btn-sm btn-primary" @click.stop="sync(c.id)">立即同步</button>
              <button class="btn btn-sm btn-danger" @click.stop="remove(c.id)">删除</button>
            </td>
          </tr>
          <tr v-if="!connectors.length"><td colspan="7" class="empty">暂无连接器，创建一个开始接入外部知识</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

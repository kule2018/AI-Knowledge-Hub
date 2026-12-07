<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { apiKeyApi } from '../api'
import type { ApiKeyInfo } from '../types'

const keys = ref<ApiKeyInfo[]>([])
const form = ref({ name: '', scopes: ['rag:query'], expires_days: null as number | null })
const createdKey = ref('')
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  keys.value = await apiKeyApi.list()
}

async function create() {
  if (!form.value.name.trim()) return
  const result = await apiKeyApi.create(form.value)
  createdKey.value = result.api_key || ''
  form.value = { name: '', scopes: ['rag:query'], expires_days: null }
  await load()
  notify('密钥已创建，请立即复制保存')
}

async function revoke(id: number) {
  await apiKeyApi.revoke(id)
  await load()
  notify('密钥已撤销')
}

async function copy() {
  await navigator.clipboard.writeText(createdKey.value)
  notify('已复制到剪贴板')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="开放 API" subtitle="签发 API 密钥，通过 X-API-Key 调用知识中台接口" />
    <div v-if="createdKey" class="card key-banner">
      <div class="section-title">新密钥（仅显示一次）</div>
      <div class="row">
        <code class="mono">{{ createdKey }}</code>
        <button class="btn btn-sm" @click="copy">复制</button>
        <button class="btn btn-sm" @click="createdKey = ''">我已保存</button>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建密钥</div>
        <div class="section-sub">密钥权限范围与有效期</div>
        <div class="field">
          <label>名称</label>
          <input v-model="form.name" class="input" placeholder="例如：客服系统接入" />
        </div>
        <div class="field">
          <label>权限范围</label>
          <div class="row">
            <label class="check"><input v-model="form.scopes" type="checkbox" value="rag:query" /> RAG 问答</label>
            <label class="check"><input v-model="form.scopes" type="checkbox" value="knowledge:read" /> 知识读取</label>
          </div>
        </div>
        <div class="field">
          <label>有效期（天，留空为长期）</label>
          <input v-model.number="form.expires_days" class="input" type="number" placeholder="90" />
        </div>
        <button class="btn btn-primary" style="margin-top: 14px" @click="create">签发密钥</button>
      </div>

      <div class="card section">
        <div class="section-title">调用示例</div>
        <div class="section-sub">使用 X-API-Key 请求头即可调用受保护接口</div>
        <pre class="code">curl -X POST http://localhost:8000/api/v1/rag/query \
  -H "X-API-Key: kh_live_xxxxx" \
  -H "Content-Type: application/json" \
  -d '{"question":"年假如何计算？"}'</pre>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">我的密钥</div>
      <table>
        <thead><tr><th>名称</th><th>前缀</th><th>范围</th><th>最近使用</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="key in keys" :key="key.id">
            <td>{{ key.name }}</td>
            <td class="mono">{{ key.key_prefix }}…</td>
            <td><span v-for="scope in key.scopes" :key="scope" class="tag">{{ scope }}</span></td>
            <td>{{ key.last_used_at?.slice(0, 16).replace('T', ' ') || '从未使用' }}</td>
            <td><span :class="key.revoked ? 'tag tag-red' : 'tag tag-green'">{{ key.revoked ? '已撤销' : '有效' }}</span></td>
            <td><button class="btn btn-sm btn-danger" :disabled="key.revoked" @click="revoke(key.id)">撤销</button></td>
          </tr>
          <tr v-if="!keys.length"><td colspan="6" class="empty">暂无密钥</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.key-banner { padding: 16px; margin-bottom: 16px; border-color: #fde68a; background: #fffbeb; }
.key-banner code { background: #fff; border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; word-break: break-all; }
.check { font-size: 12px; }
.code { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 16px; white-space: pre-wrap; font-size: 12px; line-height: 1.7; }
</style>

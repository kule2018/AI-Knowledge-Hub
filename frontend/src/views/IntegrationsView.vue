<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { BotIntegration, Webhook } from '../types'

const webhooks = ref<Webhook[]>([])
const bots = ref<BotIntegration[]>([])
const toast = ref('')
const webhookForm = ref({ url: '', events: 'document.uploaded,document.approved', secret: '', enabled: true })
const botForm = ref({ provider: 'wecom', token: '', config: '{}', enabled: true })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  webhooks.value = await enterpriseApi.webhooks()
  bots.value = await enterpriseApi.bots()
}

async function createWebhook() {
  if (!webhookForm.value.url.trim()) return
  await enterpriseApi.createWebhook({
    url: webhookForm.value.url,
    events: webhookForm.value.events.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
    secret: webhookForm.value.secret,
    enabled: webhookForm.value.enabled,
  })
  webhookForm.value.url = ''
  await load()
  notify('Webhook 已创建')
}

async function testWebhook(id: number) {
  await enterpriseApi.testWebhook(id)
  notify('测试事件已入队')
}

async function createBot() {
  let config = {}
  try { config = JSON.parse(botForm.value.config || '{}') } catch { notify('配置 JSON 格式错误'); return }
  await enterpriseApi.createBot({ provider: botForm.value.provider, token: botForm.value.token, config, enabled: botForm.value.enabled })
  botForm.value.token = ''
  await load()
  notify('机器人集成已保存')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="生态集成" subtitle="Webhook 事件推送与企微/飞书/钉钉机器人接入" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建 Webhook</div>
        <div class="section-sub">事件触发后推送 JSON 载荷到指定地址</div>
        <div class="field"><label>接收地址</label><input v-model="webhookForm.url" class="input" placeholder="https://hooks.example.com/khub" /></div>
        <div class="field"><label>订阅事件（逗号分隔）</label><input v-model="webhookForm.events" class="input" /></div>
        <div class="field"><label>签名密钥（可选）</label><input v-model="webhookForm.secret" class="input" /></div>
        <label class="check"><input v-model="webhookForm.enabled" type="checkbox" /> 启用</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createWebhook">创建 Webhook</button>
      </div>

      <div class="card section">
        <div class="section-title">机器人回调</div>
        <div class="section-sub">在企微/飞书/钉钉后台配置回调地址</div>
        <div class="field"><label>平台</label>
          <select v-model="botForm.provider" class="select">
            <option value="wecom">企业微信</option><option value="feishu">飞书</option><option value="dingtalk">钉钉</option><option value="slack">Slack</option>
          </select>
        </div>
        <div class="field"><label>校验令牌</label><input v-model="botForm.token" class="input" type="password" /></div>
        <div class="field"><label>配置（JSON）</label><textarea v-model="botForm.config" class="textarea" rows="3" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createBot">保存集成</button>
        <pre class="code" style="margin-top:14px">POST /api/v1/identity/bots/{provider}/callback
Body: { "message": "年假怎么算？", "token": "..." }</pre>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">Webhook 列表</div>
      <table>
        <thead><tr><th>地址</th><th>事件</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="w in webhooks" :key="w.id">
            <td class="mono" style="font-size:12px">{{ w.url }}</td>
            <td><span v-for="e in w.events" :key="e" class="chip">{{ e }}</span></td>
            <td><span :class="w.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ w.enabled ? '启用' : '停用' }}</span></td>
            <td><button class="btn btn-sm" @click="testWebhook(w.id)">发送测试</button></td>
          </tr>
          <tr v-if="!webhooks.length"><td colspan="4" class="empty">暂无 Webhook</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="section-title">机器人集成</div>
      <table>
        <thead><tr><th>平台</th><th>状态</th><th>配置</th></tr></thead>
        <tbody>
          <tr v-for="b in bots" :key="b.id">
            <td>{{ b.provider }}</td>
            <td><span :class="b.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ b.enabled ? '启用' : '停用' }}</span></td>
            <td class="mono" style="font-size:11px">{{ JSON.stringify(b.config) }}</td>
          </tr>
          <tr v-if="!bots.length"><td colspan="3" class="empty">暂无机器人集成</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.check { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
.code { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 12px; white-space: pre-wrap; font-size: 11px; line-height: 1.6; }
</style>

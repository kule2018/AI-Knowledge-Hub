<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { UsageRecord } from '../types'

const usage = ref<UsageRecord[]>([])
const metrics = ref('')
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

const totalCost = () => usage.value.reduce((sum, r) => sum + (r.cost || 0), 0).toFixed(6)
const totalTokens = () => usage.value.reduce((sum, r) => sum + (r.tokens_in || 0) + (r.tokens_out || 0), 0)
const avgLatency = () => usage.value.length
  ? Math.round(usage.value.reduce((sum, r) => sum + (r.latency_ms || 0), 0) / usage.value.length)
  : 0

async function load() {
  const [u, m] = await Promise.all([enterpriseApi.usage(), enterpriseApi.metrics()])
  usage.value = u
  metrics.value = m
}

async function refresh() {
  await load()
  notify('指标已刷新')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="可观测性与成本" subtitle="Prometheus 指标、Token 用量、成本统计与慢查询追踪" />

    <div class="grid grid-4">
      <div class="card stat"><div class="label">请求次数</div><div class="value">{{ usage.length }}</div></div>
      <div class="card stat"><div class="label">Token 总量</div><div class="value">{{ totalTokens() }}</div></div>
      <div class="card stat"><div class="label">估算成本 (USD)</div><div class="value">${{ totalCost() }}</div></div>
      <div class="card stat"><div class="label">平均延迟 (ms)</div><div class="value">{{ avgLatency() }}</div></div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="row-between" style="margin-bottom:12px">
          <div><div class="section-title">Prometheus 指标</div><div class="section-sub">GET /api/v1/enterprise/metrics</div></div>
          <button class="btn btn-sm" @click="refresh">刷新</button>
        </div>
        <pre class="code">{{ metrics }}</pre>
      </div>

      <div class="card section">
        <div class="section-title">限流说明</div>
        <div class="section-sub">按工作空间与 API Key 维度限流，超限时返回 429</div>
        <pre class="code">X-RateLimit-Limit: 每分钟请求上限
X-RateLimit-Remaining: 剩余配额
Retry-After: 重置等待秒数

工作空间配额可在「多租户工作空间」页调整。</pre>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">用量明细</div>
      <table>
        <thead><tr><th>时间</th><th>接口</th><th>输入 Token</th><th>输出 Token</th><th>成本</th><th>延迟</th></tr></thead>
        <tbody>
          <tr v-for="row in usage" :key="row.id">
            <td>{{ row.created_at?.slice(0, 16).replace('T', ' ') }}</td>
            <td class="mono">{{ row.endpoint }}</td>
            <td>{{ row.tokens_in }}</td><td>{{ row.tokens_out }}</td>
            <td>${{ row.cost?.toFixed(6) }}</td>
            <td><span :class="row.latency_ms > 2000 ? 'tag tag-red' : row.latency_ms > 800 ? 'tag tag-amber' : 'tag tag-green'">{{ row.latency_ms }} ms</span></td>
          </tr>
          <tr v-if="!usage.length"><td colspan="6" class="empty">暂无用量记录</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.code { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 14px; white-space: pre-wrap; font-size: 12px; line-height: 1.7; min-height: 120px; }
</style>

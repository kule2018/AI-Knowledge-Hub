<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { analyticsApi } from '../api'
import type { DocumentHealth, KnowledgeGap } from '../types'

const gaps = ref<KnowledgeGap[]>([])
const docs = ref<DocumentHealth[]>([])
const days = ref(30)
const toast = ref('')
const levelFilter = ref('all')

const filteredDocs = computed(() =>
  levelFilter.value === 'all' ? docs.value : docs.value.filter((d) => d.level === levelFilter.value)
)
const riskCount = computed(() => docs.value.filter((d) => d.level === 'risk').length)
const avgScore = computed(() =>
  docs.value.length ? Math.round(docs.value.reduce((s, d) => s + d.score, 0) / docs.value.length) : 0
)

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const [g, d] = await Promise.all([analyticsApi.knowledgeGaps(days.value), analyticsApi.documentHealth()])
  gaps.value = g
  docs.value = d
}

async function createTicket(question: string) {
  const result = await analyticsApi.gapToTicket(question)
  notify(`已创建工单 ${result.code}`)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="知识运营" subtitle="从真实问答中发现知识缺口，并持续治理文档健康度" />

    <div class="grid grid-3">
      <div class="card stat"><div class="label">知识缺口</div><div class="value" style="color:var(--amber)">{{ gaps.length }}</div></div>
      <div class="card stat"><div class="label">高风险文档</div><div class="value" style="color:var(--red)">{{ riskCount }}</div></div>
      <div class="card stat"><div class="label">平均健康分</div><div class="value">{{ avgScore }}</div></div>
    </div>

    <div class="card section">
      <div class="row-between" style="margin-bottom:14px">
        <div>
          <div class="section-title">知识缺口挖掘</div>
          <div class="section-sub">聚合无命中问答与低分反馈，定位需要补充的知识</div>
        </div>
        <div class="row">
          <select v-model.number="days" class="select compact" @change="load">
            <option :value="7">近 7 天</option><option :value="30">近 30 天</option><option :value="90">近 90 天</option>
          </select>
        </div>
      </div>
      <table>
        <thead><tr><th>问题</th><th>缺口类型</th><th>次数</th><th>平均评分</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="gap in gaps" :key="gap.question + gap.type">
            <td>{{ gap.question }}</td>
            <td><span :class="gap.type === 'no_source' ? 'tag tag-red' : 'tag tag-amber'">
              {{ gap.type === 'no_source' ? '无命中' : '评分偏低' }}
            </span></td>
            <td>{{ gap.count }}</td>
            <td>{{ gap.avg_rating ? gap.avg_rating.toFixed(1) : '-' }}</td>
            <td><button class="btn btn-sm btn-primary" @click="createTicket(gap.sample)">建补充工单</button></td>
          </tr>
          <tr v-if="!gaps.length"><td colspan="5" class="empty">近 {{ days }} 天未发现明显知识缺口</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="row-between" style="margin-bottom:14px">
        <div>
          <div class="section-title">文档健康度</div>
          <div class="section-sub">综合过期、责任人、访问频次与引用评分计算</div>
        </div>
        <div class="row">
          <button v-for="f in ['all', 'healthy', 'warning', 'risk']" :key="f" class="btn btn-sm" :class="{ 'btn-primary': levelFilter === f }" @click="levelFilter = f">
            {{ { all: '全部', healthy: '健康', warning: '预警', risk: '高风险' }[f] }}
          </button>
        </div>
      </div>
      <table>
        <thead><tr><th>文档</th><th>健康分</th><th>等级</th><th>风险原因</th><th>责任人</th><th>最近访问</th></tr></thead>
        <tbody>
          <tr v-for="doc in filteredDocs" :key="doc.id">
            <td>{{ doc.name }}</td>
            <td><strong>{{ doc.score }}</strong></td>
            <td><span :class="doc.level === 'risk' ? 'tag tag-red' : doc.level === 'warning' ? 'tag tag-amber' : 'tag tag-green'">
              {{ doc.level === 'risk' ? '高风险' : doc.level === 'warning' ? '预警' : '健康' }}
            </span></td>
            <td><span v-for="reason in doc.reasons" :key="reason" class="chip">{{ reason }}</span><span v-if="!doc.reasons.length">-</span></td>
            <td>{{ doc.owner_id ? `#${doc.owner_id}` : '未指定' }}</td>
            <td>{{ doc.last_accessed_at?.slice(0, 10) || '从未' }}</td>
          </tr>
          <tr v-if="!filteredDocs.length"><td colspan="6" class="empty">暂无文档</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.select.compact { width: 120px; padding: 6px 8px; font-size: 12px; }
</style>

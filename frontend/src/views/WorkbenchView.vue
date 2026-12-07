<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { insightApi } from '../api'
import type { HomeData } from '../types'

const home = ref<HomeData | null>(null)
const question = ref('')
const chatAnswer = ref('')
const chart = ref<Array<{ label: string; value: number }>>([])
const loading = ref(false)
const suggestions = ['近 30 天问答量趋势', '用户满意度怎么样', '成本用了多少', '工单处理情况']
const maxValue = computed(() => Math.max(1, ...chart.value.map((x) => x.value)))

async function load() {
  home.value = await insightApi.home()
}

async function ask(text?: string) {
  const q = (text ?? question.value).trim()
  if (!q || loading.value) return
  loading.value = true
  try {
    const result = await insightApi.chatbi(q)
    chatAnswer.value = result.answer
    chart.value = result.chart
    question.value = ''
  } finally {
    loading.value = false
  }
}

onMounted(() => { load(); ask('近 30 天问答量趋势') })
</script>

<template>
  <div>
    <PageHeader title="个性化工作台" subtitle="我的关注 / 最近更新 / 推荐内容与自然语言数据洞察" />

    <div v-if="home" class="grid grid-4">
      <div class="card stat"><div class="label">我的问答</div><div class="value">{{ home.stats.queries }}</div></div>
      <div class="card stat"><div class="label">我的会话</div><div class="value">{{ home.stats.conversations }}</div></div>
      <div class="card stat"><div class="label">可见文档</div><div class="value">{{ home.stats.visible_docs }}</div></div>
      <div class="card stat"><div class="label">待我处理</div><div class="value" style="color:var(--amber)">{{ home.drafts.length }}</div></div>
    </div>

    <div class="grid grid-2 board">
      <div class="card section">
        <div class="section-title">最近更新</div>
        <div class="section-sub">我有权限的文档中最近变更的内容</div>
        <div v-for="doc in home?.recent || []" :key="doc.id" class="row-item">
          <strong>{{ doc.name }}</strong>
          <span>v{{ doc.version }} · {{ doc.updated_at?.slice(0, 16).replace('T', ' ') }}</span>
        </div>
        <div v-if="!home?.recent.length" class="empty">暂无文档</div>
      </div>

      <div class="card section">
        <div class="section-title">为你推荐</div>
        <div class="section-sub">我负责的、或长期未复核的知识</div>
        <div v-for="doc in home?.recommended || []" :key="doc.id" class="row-item">
          <strong>{{ doc.name }}</strong>
          <span class="tag">{{ doc.reason }}</span>
        </div>
        <div v-if="!home?.recommended.length" class="empty">暂无推荐</div>
      </div>
    </div>

    <div class="grid grid-2 board">
      <div class="card section">
        <div class="section-title">我的收藏</div>
        <div v-for="fav in home?.favorites || []" :key="fav.id" class="row-item">
          <strong>{{ fav.title }}</strong>
          <span>片段 #{{ fav.chunk_id || '-' }}</span>
        </div>
        <div v-if="!home?.favorites.length" class="empty">暂无收藏，可在全局搜索中收藏结果</div>
      </div>

      <div class="card section">
        <div class="section-title">ChatBI · 自然语言数据洞察</div>
        <div class="section-sub">直接提问运营数据，自动返回结论与图表</div>
        <div class="row">
          <input v-model="question" class="input" placeholder="例如：满意度怎么样" @keyup.enter="ask()" />
          <button class="btn btn-primary" :disabled="loading" @click="ask()">{{ loading ? '分析中…' : '提问' }}</button>
        </div>
        <div class="suggestions">
          <button v-for="s in suggestions" :key="s" class="chip clickable" @click="ask(s)">{{ s }}</button>
        </div>
        <div v-if="chatAnswer" class="answer">{{ chatAnswer }}</div>
        <div v-if="chart.length" class="bars">
          <div v-for="item in chart" :key="item.label" class="bar-item">
            <div class="bar" :style="{ height: `${Math.max(6, (item.value / maxValue) * 90)}px` }"><span>{{ item.value }}</span></div>
            <small>{{ item.label }}</small>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.board .section { margin-top: 0; }
.row-item { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.row-item strong { max-width: 70%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-item span { color: var(--muted); }
.suggestions { margin-top: 10px; }
.answer { margin-top: 14px; background: #f8fafc; border-radius: 8px; padding: 12px; font-size: 13px; line-height: 1.7; }
.bars { display: flex; align-items: flex-end; gap: 10px; margin-top: 16px; height: 120px; overflow-x: auto; }
.bar-item { display: flex; flex-direction: column; align-items: center; gap: 4px; min-width: 34px; }
.bar { width: 26px; background: var(--primary); border-radius: 5px 5px 0 0; position: relative; }
.bar span { position: absolute; top: -16px; left: 50%; transform: translateX(-50%); font-size: 10px; color: var(--muted); }
.bar-item small { font-size: 10px; color: var(--muted); }
</style>

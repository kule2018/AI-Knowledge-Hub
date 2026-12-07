<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import StatCard from '../components/StatCard.vue'
import { analyticsApi } from '../api'
import type { AnalyticsOverview } from '../types'

const overview = ref<AnalyticsOverview>({
  query_count: 0, avg_latency_ms: 0, feedback_count: 0, avg_rating: 0,
  open_tickets: 0, resolved_tickets: 0, base_count: 0, indexed_docs: 0,
})
const daily = ref<{ day: string; count: number }[]>([])
const top = ref<{ question: string; count: number }[]>([])
const distribution = ref<{ rating: number; count: number }[]>([])
const queries = ref<any[]>([])

const maxDaily = computed(() => Math.max(1, ...daily.value.map((item) => item.count)))
const maxTop = computed(() => Math.max(1, ...top.value.map((item) => item.count)))

async function load() {
  const [o, d, t, dist, q] = await Promise.all([
    analyticsApi.overview(),
    analyticsApi.daily(),
    analyticsApi.topQuestions(),
    analyticsApi.distribution(),
    analyticsApi.queries(),
  ])
  overview.value = o
  daily.value = d
  top.value = t
  distribution.value = dist
  queries.value = q
}

onMounted(load)
</script>

<template>
  <div>
    <PageHeader title="运营看板" subtitle="近 7 天问答量、反馈评分、工单与知识覆盖情况" />
    <div class="grid grid-4">
      <StatCard label="问答次数" :value="overview.query_count" hint="近 7 天" />
      <StatCard label="平均响应" :value="`${overview.avg_latency_ms}ms`" hint="检索 + 生成" />
      <StatCard label="平均评分" :value="overview.avg_rating || '-'" hint="用户反馈" />
      <StatCard label="待处理工单" :value="overview.open_tickets" hint="已解决 {{ overview.resolved_tickets }}" />
    </div>

    <div class="grid grid-2 charts">
      <div class="card section">
        <div class="section-title">每日问答趋势</div>
        <div class="section-sub">按查询日志统计，单位：次</div>
        <div class="bars">
          <div v-for="item in daily" :key="item.day" class="bar-item">
            <div class="bar" :style="{ height: `${Math.max(6, (item.count / maxDaily) * 120)}px` }">
              <span>{{ item.count }}</span>
            </div>
            <small>{{ item.day.slice(5) }}</small>
          </div>
          <div v-if="!daily.length" class="empty">暂无问答记录</div>
        </div>
      </div>
      <div class="card section">
        <div class="section-title">热门问题</div>
        <div class="section-sub">重复提问最多的问题</div>
        <div v-for="item in top" :key="item.question" class="hot">
          <div class="row-between"><span>{{ item.question }}</span><strong>{{ item.count }}</strong></div>
          <div class="progress"><span :style="{ width: `${(item.count / maxTop) * 100}%` }" /></div>
        </div>
        <div v-if="!top.length" class="empty">暂无热门问题</div>
      </div>
    </div>

    <div class="grid grid-2 charts">
      <div class="card section">
        <div class="section-title">反馈评分分布</div>
        <div class="section-sub">共 {{ overview.feedback_count }} 条反馈</div>
        <div v-for="item in distribution" :key="item.rating" class="rating-row">
          <span>{{ item.rating }} 星</span>
          <div class="progress"><span :style="{ width: `${(item.count / Math.max(1, overview.feedback_count)) * 100}%` }" /></div>
          <strong>{{ item.count }}</strong>
        </div>
        <div v-if="!distribution.length" class="empty">暂无反馈</div>
      </div>
      <div class="card section">
        <div class="section-title">知识覆盖</div>
        <div class="section-sub">可见知识库与已索引文档</div>
        <div class="coverage">
          <div><span>知识库</span><strong>{{ overview.base_count }}</strong></div>
          <div><span>已索引文档</span><strong>{{ overview.indexed_docs }}</strong></div>
          <div><span>已解决工单</span><strong>{{ overview.resolved_tickets }}</strong></div>
        </div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">最近问答</div>
      <table>
        <thead><tr><th>问题</th><th>知识库</th><th>来源数</th><th>耗时</th><th>时间</th></tr></thead>
        <tbody>
          <tr v-for="item in queries.slice(0, 10)" :key="item.id">
            <td>{{ item.question }}</td>
            <td>#{{ item.base_id || '-' }}</td>
            <td>{{ item.source_count }}</td>
            <td>{{ item.latency_ms }}ms</td>
            <td>{{ item.created_at.slice(11, 19) }}</td>
          </tr>
          <tr v-if="!queries.length"><td colspan="5" class="empty">暂无问答记录</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.charts { margin-top: 16px; }
.bars { display: flex; align-items: flex-end; gap: 10px; height: 170px; padding-top: 10px; }
.bar-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; }
.bar { width: 100%; max-width: 42px; background: #3b82f6; border-radius: 5px 5px 0 0; position: relative; }
.bar span { position: absolute; top: -18px; left: 0; right: 0; text-align: center; font-size: 10px; color: #64748b; }
.bar-item small { color: var(--muted); font-size: 10px; }
.hot { margin-bottom: 12px; font-size: 12px; }
.progress { height: 5px; background: #f1f5f9; border-radius: 99px; margin-top: 5px; overflow: hidden; }
.progress span { display: block; height: 100%; background: #60a5fa; border-radius: 99px; }
.rating-row { display: grid; grid-template-columns: 36px 1fr 30px; gap: 10px; align-items: center; font-size: 12px; margin-bottom: 10px; }
.coverage { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.coverage > div { background: #f8fafc; border-radius: 8px; padding: 14px; display: flex; flex-direction: column; gap: 8px; }
.coverage span { color: var(--muted); font-size: 11px; }
.coverage strong { font-size: 20px; }
</style>

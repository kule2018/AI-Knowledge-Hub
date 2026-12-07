<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { ragApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { PipelineStage, Source, Stage } from '../types'

const knowledge = useKnowledgeStore()
const stages = ref<PipelineStage[]>([])
const query = ref('')
const results = ref<Source[]>([])
const timings = ref<Stage[]>([])
const loading = ref(false)

onMounted(async () => {
  stages.value = await ragApi.pipeline()
})

async function run() {
  if (!query.value.trim() || loading.value) return
  loading.value = true
  try {
    const response = await ragApi.search(query.value, knowledge.currentBaseId)
    results.value = response.results
    timings.value = response.pipeline
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <PageHeader title="检索流水线" subtitle="查看 RAG 检索链路并在在线试跑中验证召回效果" />
    <div class="card section">
      <div class="row-between" style="margin-bottom: 14px">
        <div>
          <div class="section-title">检索流水线</div>
          <div class="section-sub">从问题到答案的六个阶段，参数来自当前后端环境配置</div>
        </div>
        <span class="tag tag-green">Embedding 就绪</span>
      </div>
      <div class="stage-grid">
        <div v-for="(stage, index) in stages" :key="stage.key" class="stage">
          <div class="stage-num">{{ index + 1 }}</div>
          <div class="stage-title">{{ stage.label }}</div>
          <div class="stage-desc">{{ stage.description }}</div>
          <div class="stage-config">{{ stage.config }}</div>
        </div>
      </div>
      <div class="chips">
        <span class="chip">向量维度 1024</span>
        <span class="chip">子块 500 字</span>
        <span class="chip">重排 Top-5</span>
        <span class="chip">存储 local</span>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">在线试跑</div>
      <div class="section-sub">当前知识库：{{ knowledge.currentName() }}</div>
      <div class="row">
        <input v-model="query" class="input" placeholder="员工离职需要办理哪些手续？" @keyup.enter="run" />
        <button class="btn btn-primary" :disabled="loading" @click="run">开始检索</button>
      </div>
      <div v-if="timings.length" class="chips timing">
        <span v-for="item in timings" :key="item.name" class="chip">{{ item.label }} · {{ item.elapsed_ms }}ms</span>
      </div>
      <div v-for="source in results" :key="source.chunk_id" class="result">
        <div class="row-between">
          <strong>{{ source.doc_name }} <span class="muted">#{{ source.seq }}</span></strong>
          <span class="tag">{{ source.score.toFixed(4) }}</span>
        </div>
        <p>{{ source.content.slice(0, 220) }}{{ source.content.length > 220 ? '……' : '' }}</p>
      </div>
      <div v-if="!results.length && !loading" class="empty">输入问题并点击「开始检索」查看 Hybrid Search 结果</div>
    </div>
  </div>
</template>

<style scoped>
.stage-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 1200px) { .stage-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 700px) { .stage-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.stage { border: 1px solid var(--border); border-radius: 9px; padding: 14px; min-height: 128px; }
.stage-num { width: 22px; height: 22px; border-radius: 6px; background: #eff6ff; color: var(--primary); display: grid; place-items: center; font-size: 11px; margin-bottom: 10px; }
.stage-title { font-weight: 600; font-size: 13px; }
.stage-desc { color: var(--muted); font-size: 11px; margin-top: 6px; line-height: 1.5; }
.stage-config { color: #475569; font-size: 11px; margin-top: 10px; }
.chips { margin-top: 14px; }
.chips.timing { margin: 14px 0; }
.result { border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.result p { color: #475569; font-size: 12px; line-height: 1.65; margin: 8px 0 0; }
.muted { color: var(--muted); font-weight: 400; font-size: 11px; }
</style>

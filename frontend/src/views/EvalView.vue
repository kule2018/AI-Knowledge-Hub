<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import StatCard from '../components/StatCard.vue'
import { evalApi, knowledgeApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { EvalCase, EvalDataset, EvalRun } from '../types'

const knowledge = useKnowledgeStore()
const datasets = ref<EvalDataset[]>([])
const selected = ref<EvalDataset | null>(null)
const cases = ref<EvalCase[]>([])
const runs = ref<EvalRun[]>([])
const selectedRun = ref<EvalRun | null>(null)
const datasetForm = ref('')
const caseForm = ref({ question: '', expected_answer: '', expected_doc_ids: '' })
const toast = ref('')
const docs = ref<any[]>([])

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  datasets.value = await evalApi.datasets()
  runs.value = await evalApi.runs()
  docs.value = (await knowledgeApi.documents()).items
  if (!selected.value && datasets.value.length) await select(datasets.value[0])
}

async function select(dataset: EvalDataset) {
  selected.value = dataset
  cases.value = await evalApi.cases(dataset.id)
}

async function createDataset() {
  if (!datasetForm.value.trim()) return
  const dataset = await evalApi.createDataset({
    name: datasetForm.value,
    base_id: knowledge.currentBaseId,
  })
  datasetForm.value = ''
  await load()
  await select(dataset)
  notify('评测集已创建')
}

async function addCase() {
  if (!selected.value || !caseForm.value.question.trim()) return
  await evalApi.addCase(selected.value.id, {
    question: caseForm.value.question,
    expected_answer: caseForm.value.expected_answer,
    expected_doc_ids: caseForm.value.expected_doc_ids.split(/[,，]/).map((x) => Number(x.trim())).filter(Boolean),
  })
  caseForm.value = { question: '', expected_answer: '', expected_doc_ids: '' }
  await select(selected.value)
  notify('评测用例已添加')
}

async function importFromFeedback() {
  if (!selected.value) return
  const result = await evalApi.importFeedback(selected.value.id)
  await select(selected.value)
  notify(`已从低分反馈导入 ${result.added} 个用例`)
}

async function runEval() {
  if (!selected.value) return
  const run = await evalApi.run(selected.value.id, knowledge.currentBaseId)
  selectedRun.value = run
  runs.value = await evalApi.runs()
  notify(`评测完成：Recall@K ${(run.recall_at_k * 100).toFixed(0)}%`)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="RAG 评测中心" subtitle="用黄金问题集度量召回率、MRR 与响应延迟" />
    <div class="grid grid-4">
      <StatCard label="评测集" :value="datasets.length" />
      <StatCard label="评测运行" :value="runs.length" />
      <StatCard label="最新 Recall@K" :value="runs.length ? `${(runs[0].recall_at_k * 100).toFixed(0)}%` : '-'" />
      <StatCard label="最新 MRR" :value="runs.length ? runs[0].mrr.toFixed(3) : '-'" />
    </div>

    <div class="grid grid-2 board">
      <div class="card section">
        <div class="section-title">评测集</div>
        <div class="section-sub">每个评测集包含若干问题与期望命中文档</div>
        <div class="row">
          <input v-model="datasetForm" class="input" placeholder="新评测集名称" @keyup.enter="createDataset" />
          <button class="btn btn-primary" @click="createDataset">创建</button>
        </div>
        <button v-for="dataset in datasets" :key="dataset.id" class="item" :class="{ active: dataset.id === selected?.id }" @click="select(dataset)">
          <strong>{{ dataset.name }}</strong>
          <span class="meta">知识库 #{{ dataset.base_id || '-' }} · {{ dataset.created_at.slice(0, 10) }}</span>
        </button>
      </div>

      <div class="card section">
        <template v-if="selected">
          <div class="row-between">
            <div>
              <div class="section-title">{{ selected.name }}</div>
              <div class="section-sub">{{ cases.length }} 个用例 · 当前知识库 {{ knowledge.currentName() }}</div>
            </div>
            <div class="row">
              <button class="btn" @click="importFromFeedback">从反馈导入</button>
              <button class="btn btn-primary" @click="runEval">运行评测</button>
            </div>
          </div>
          <div class="case-form">
            <input v-model="caseForm.question" class="input" placeholder="测试问题" />
            <input v-model="caseForm.expected_answer" class="input" placeholder="期望答案（可选）" />
            <input v-model="caseForm.expected_doc_ids" class="input" placeholder="期望命中文档 ID，逗号分隔" />
            <button class="btn" @click="addCase">添加用例</button>
          </div>
          <div v-for="item in cases" :key="item.id" class="case">
            <div class="row-between">
              <strong>{{ item.question }}</strong>
              <button class="btn btn-sm btn-danger" @click="evalApi.deleteCase(item.id).then(() => select(selected!))">删除</button>
            </div>
            <span class="meta">期望文档：{{ item.expected_doc_ids.join(', ') || '未指定' }}</span>
          </div>
        </template>
        <div v-else class="empty">创建或选择一个评测集</div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">评测记录</div>
      <div class="grid grid-3">
        <button v-for="run in runs" :key="run.id" class="run" :class="{ active: run.id === selectedRun?.id }" @click="selectedRun = run">
          <strong>#{{ run.id }} · {{ run.status }}</strong>
          <span>Recall {{ (run.recall_at_k * 100).toFixed(0) }}% · MRR {{ run.mrr.toFixed(2) }} · {{ run.avg_latency_ms }}ms</span>
        </button>
      </div>
      <div v-if="selectedRun" class="details">
        <div class="section-title">逐条结果</div>
        <div v-for="(detail, index) in selectedRun.details" :key="index" class="detail">
          <div class="row-between">
            <span>{{ detail.question }}</span>
            <span :class="detail.hit ? 'tag tag-green' : 'tag tag-red'">{{ detail.hit ? '命中' : '未命中' }}</span>
          </div>
          <div class="meta">期望 {{ detail.expected_doc_ids.join(',') || '-' }} · 实际 {{ detail.retrieved_doc_ids.join(',') || '-' }} · {{ detail.latency_ms }}ms</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.board .section { margin-top: 0; }
.item, .run { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; }
.item:hover, .item.active, .run:hover, .run.active { border-color: #bfdbfe; background: #eff6ff; }
.item strong, .run strong { font-size: 12px; display: block; }
.meta { color: var(--muted); font-size: 11px; display: block; margin-top: 5px; }
.case-form { display: grid; grid-template-columns: 1.4fr 1fr 1fr auto; gap: 8px; margin: 14px 0; }
.case { border-bottom: 1px solid #f1f5f9; padding: 8px 0; font-size: 12px; }
.details { margin-top: 18px; }
.detail { border-bottom: 1px solid #f1f5f9; padding: 8px 0; font-size: 12px; }
</style>

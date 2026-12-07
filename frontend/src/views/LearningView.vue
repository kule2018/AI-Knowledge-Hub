<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { learningApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { LearningPath, LearningPathDetail } from '../types'

const knowledge = useKnowledgeStore()
const paths = ref<LearningPath[]>([])
const current = ref<LearningPathDetail | null>(null)
const toast = ref('')
const form = ref({ name: '', description: '', role: '' })
const stepForm = ref({ title: '', doc_id: null as number | null, note: '' })

const progress = computed(() => {
  if (!current.value?.steps.length) return 0
  return Math.round((current.value.completed / current.value.steps.length) * 100)
})

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  paths.value = await learningApi.paths()
  if (current.value && paths.value.some((p) => p.id === current.value?.id)) {
    await open(current.value.id)
  } else if (!current.value && paths.value.length) {
    await open(paths.value[0].id)
  }
}

async function open(id: number) {
  current.value = await learningApi.get(id)
}

async function createPath() {
  if (!form.value.name.trim()) return
  const row = await learningApi.create(form.value)
  form.value = { name: '', description: '', role: '' }
  await load()
  await open(row.id)
  notify('学习路径已创建')
}

async function removePath(id: number) {
  await learningApi.remove(id)
  if (current.value?.id === id) current.value = null
  await load()
  notify('学习路径已删除')
}

async function addStep() {
  if (!current.value) return
  await learningApi.addStep(current.value.id, stepForm.value)
  stepForm.value = { title: '', doc_id: null, note: '' }
  await open(current.value.id)
  notify('学习步骤已添加')
}

async function autoGenerate() {
  if (!current.value) return
  const result = await learningApi.autoGenerate(current.value.id, knowledge.currentBaseId ?? null)
  await open(current.value.id)
  notify(`自动生成 ${result.created} 个步骤`)
}

async function toggle(stepId: number) {
  await learningApi.complete(stepId)
  if (current.value) await open(current.value.id)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="学习路径与知识地图" subtitle="面向岗位与新员工，把知识组织成循序渐进的学习地图" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">新建学习路径</div>
        <div class="field"><label>名称</label><input v-model="form.name" class="input" placeholder="例如：新员工入职 30 天" /></div>
        <div class="field"><label>描述</label><input v-model="form.description" class="input" placeholder="适用人群与目标" /></div>
        <div class="field"><label>适用角色</label><input v-model="form.role" class="input" placeholder="例如：新人 / 客服 / 研发" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createPath">创建路径</button>
      </div>

      <div class="card section">
        <div class="section-title">路径列表</div>
        <div v-for="path in paths" :key="path.id" class="path-item" :class="{ active: path.id === current?.id }">
          <button class="path-title" @click="open(path.id)">
            <strong>{{ path.name }}</strong>
            <span>{{ path.role || '通用' }} · {{ path.description }}</span>
          </button>
          <button class="btn btn-sm btn-danger" @click="removePath(path.id)">删</button>
        </div>
        <div v-if="!paths.length" class="empty">暂无学习路径</div>
      </div>
    </div>

    <div v-if="current" class="card section">
      <div class="row-between">
        <div>
          <div class="section-title">{{ current.name }}</div>
          <div class="section-sub">{{ current.description || '暂无描述' }} · 完成 {{ current.completed }}/{{ current.steps.length }} ({{ progress }}%)</div>
        </div>
        <button class="btn" @click="autoGenerate">从最新文档自动生成步骤</button>
      </div>
      <div class="progress"><span :style="{ width: `${progress}%` }" /></div>

      <div class="row" style="margin-top:16px">
        <input v-model="stepForm.title" class="input" placeholder="步骤标题" />
        <input v-model.number="stepForm.doc_id" class="input" type="number" placeholder="关联文档 ID" style="max-width:160px" />
        <input v-model="stepForm.note" class="input" placeholder="学习提示" />
        <button class="btn btn-primary" @click="addStep">添加步骤</button>
      </div>

      <div class="steps">
        <div v-for="step in current.steps" :key="step.id" class="step" :class="{ done: step.completed }">
          <button class="check" @click="toggle(step.id)">{{ step.completed ? '✓' : '' }}</button>
          <div>
            <strong>{{ step.title || `步骤 ${step.seq}` }}</strong>
            <div class="meta">{{ step.note || '暂无提示' }}<span v-if="step.doc_id"> · 文档 #{{ step.doc_id }}</span></div>
          </div>
        </div>
        <div v-if="!current.steps.length" class="empty">暂无学习步骤，可手动添加或自动生成</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.path-item { display: flex; align-items: center; gap: 8px; border: 1px solid var(--border); border-radius: 8px; padding: 9px 11px; margin-bottom: 8px; }
.path-item.active { border-color: #bfdbfe; background: #eff6ff; }
.path-title { flex: 1; text-align: left; border: none; background: none; cursor: pointer; }
.path-title strong, .path-title span { display: block; font-size: 12px; }
.path-title span { color: var(--muted); margin-top: 4px; }
.progress { height: 8px; background: #eef2f7; border-radius: 999px; margin-top: 12px; overflow: hidden; }
.progress span { display: block; height: 100%; background: var(--primary); }
.steps { margin-top: 16px; }
.step { display: flex; gap: 12px; align-items: flex-start; padding: 12px; border-bottom: 1px solid #f1f5f9; }
.step strong { font-size: 13px; }
.step.done strong { text-decoration: line-through; color: var(--muted); }
.check { flex: 0 0 24px; height: 24px; border: 1px solid var(--border); border-radius: 6px; background: #fff; cursor: pointer; color: var(--green); }
.meta { color: var(--muted); font-size: 11px; margin-top: 4px; }
</style>

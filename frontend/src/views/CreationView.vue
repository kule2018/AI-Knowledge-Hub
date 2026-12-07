<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { creationApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { CreationOutput, CreationTemplate } from '../types'

const knowledge = useKnowledgeStore()
const templates = ref<CreationTemplate[]>([])
const outputs = ref<CreationOutput[]>([])
const selected = ref<CreationOutput | null>(null)
const activeTemplateId = ref(0)
const topic = ref('')
const toast = ref('')
const generating = ref(false)
const form = ref({ name: '', category: 'faq', prompt: '' })

const CATEGORIES = [
  { value: 'faq', label: 'FAQ 问答集' },
  { value: 'training', label: '培训材料' },
  { value: 'quiz', label: '考试试题' },
  { value: 'report', label: '汇报稿' },
  { value: 'summary', label: '分层摘要' },
]

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  templates.value = await creationApi.templates()
  outputs.value = await creationApi.outputs()
  if (!activeTemplateId.value && templates.value.length) activeTemplateId.value = templates.value[0].id
  if (!selected.value && outputs.value.length) selected.value = outputs.value[0]
}

async function createTemplate() {
  if (!form.value.name.trim()) return
  const created = await creationApi.createTemplate(form.value)
  form.value = { name: '', category: 'faq', prompt: '' }
  await load()
  activeTemplateId.value = created.id
  notify('创作模板已创建')
}

async function generate() {
  if (!activeTemplateId.value) { notify('请先创建模板'); return }
  generating.value = true
  try {
    const result = await creationApi.generate({
      template_id: activeTemplateId.value,
      base_id: knowledge.currentBaseId ?? null,
      topic: topic.value,
    })
    selected.value = result
    await load()
    notify('内容已生成')
  } catch (e: any) {
    notify(e.message || '生成失败')
  } finally {
    generating.value = false
  }
}

async function remove(id: number) {
  await creationApi.remove(id)
  if (selected.value?.id === id) selected.value = null
  await load()
  notify('已删除')
}

async function copyContent() {
  if (!selected.value) return
  await navigator.clipboard.writeText(selected.value.content)
  notify('内容已复制')
}

function categoryLabel(value: string) {
  return CATEGORIES.find((c) => c.value === value)?.label || value
}

watch(() => templates.value, (rows) => {
  if (rows.length && !rows.some((t) => t.id === activeTemplateId.value)) activeTemplateId.value = rows[0].id
})

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="AI 创作工作台" subtitle="基于知识库生成 FAQ、培训材料、试题与汇报稿" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">快速生成</div>
        <div class="section-sub">系统会从当前知识库检索相关资料，再交给 LLM 归纳创作</div>
        <div class="field"><label>选择模板</label>
          <select v-model.number="activeTemplateId" class="select">
            <option v-for="t in templates" :key="t.id" :value="t.id">{{ t.name }} · {{ categoryLabel(t.category) }}</option>
          </select>
        </div>
        <div class="field"><label>创作主题（可选）</label><input v-model="topic" class="input" placeholder="例如：新员工入职流程" /></div>
        <button class="btn btn-primary" style="margin-top:14px" :disabled="generating" @click="generate">
          {{ generating ? '生成中…' : '开始创作' }}
        </button>
      </div>

      <div class="card section">
        <div class="section-title">自定义模板</div>
        <div class="field"><label>名称</label><input v-model="form.name" class="input" placeholder="例如：产品培训手册" /></div>
        <div class="field"><label>类型</label>
          <select v-model="form.category" class="select"><option v-for="c in CATEGORIES" :key="c.value" :value="c.value">{{ c.label }}</option></select>
        </div>
        <div class="field"><label>生成指令（可选）</label><textarea v-model="form.prompt" class="textarea" rows="3" placeholder="留空使用类型默认指令" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createTemplate">创建模板</button>
      </div>
    </div>

    <div class="grid grid-2 board">
      <div class="card section">
        <div class="section-title">创作记录</div>
        <button v-for="item in outputs" :key="item.id" class="item" :class="{ active: item.id === selected?.id }" @click="selected = item">
          <strong>{{ item.title }}</strong>
          <span class="meta">{{ item.created_at?.slice(0, 16).replace('T', ' ') }} · {{ item.doc_ids.length }} 篇引用</span>
        </button>
        <div v-if="!outputs.length" class="empty">暂无创作记录</div>
      </div>
      <div class="card section">
        <template v-if="selected">
          <div class="row-between">
            <div>
              <div class="section-title">{{ selected.title }}</div>
              <div class="section-sub">引用文档：{{ selected.doc_ids.join(', ') || '-' }}</div>
            </div>
            <div class="row">
              <button class="btn btn-sm" @click="copyContent">复制</button>
              <button class="btn btn-sm btn-danger" @click="remove(selected.id)">删除</button>
            </div>
          </div>
          <pre class="content">{{ selected.content }}</pre>
        </template>
        <div v-else class="empty">选择一条创作记录查看内容</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.board .section { margin-top: 0; }
.item { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; }
.item:hover, .item.active { border-color: #bfdbfe; background: #eff6ff; }
.item strong { font-size: 12px; display: block; }
.meta { color: var(--muted); font-size: 11px; display: block; margin-top: 5px; }
.content { white-space: pre-wrap; font-family: inherit; line-height: 1.75; font-size: 13px; background: #f8fafc; border-radius: 8px; padding: 16px; max-height: 58vh; overflow-y: auto; color: #334155; }
</style>

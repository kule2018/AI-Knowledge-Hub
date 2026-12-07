<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import TableViewer from '../components/TableViewer.vue'
import { multimodalApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { ImageAsset, MultimodalResult, TableData, VisionStatus } from '../types'

const knowledge = useKnowledgeStore()
const tables = ref<TableData[]>([])
const selectedTables = ref<number[]>([])
const image = ref<ImageAsset | null>(null)
const result = ref<MultimodalResult | null>(null)
const question = ref('')
const busy = ref(false)
const toast = ref('')
const vision = ref<VisionStatus | null>(null)

async function loadVision() {
  vision.value = await multimodalApi.visionStatus()
}

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  tables.value = await multimodalApi.tables()
}

async function onUpload(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  busy.value = true
  try {
    const uploaded = await multimodalApi.uploadImage(file)
    image.value = {
      id: uploaded.id,
      doc_id: null,
      file_key: uploaded.file_key,
      page_no: null,
      bbox: { regions: uploaded.regions },
      text: uploaded.text,
      confidence: uploaded.confidence,
      width: null,
      height: null,
      source: 'upload',
    }
    notify(`上传成功，识别 ${uploaded.regions?.length || 0} 个文字区域`)
  } catch (e: any) {
    notify(e.message || '上传失败')
  } finally {
    busy.value = false
  }
}

async function askTable() {
  if (!question.value.trim() || !selectedTables.value.length) return
  busy.value = true
  try {
    const res = await multimodalApi.askTable(question.value, selectedTables.value)
    result.value = { answer: res.answer, confidence: res.confidence }
  } finally { busy.value = false }
}

async function askImage() {
  if (!image.value || !question.value.trim()) return
  busy.value = true
  try {
    const res = await multimodalApi.askImage(image.value.id, question.value)
    result.value = { answer: res.answer, confidence: res.confidence, regions: res.regions }
  } finally { busy.value = false }
}

async function askHybrid() {
  if (!question.value.trim()) return
  busy.value = true
  try {
    result.value = await multimodalApi.hybridAsk(question.value, {
      imageId: image.value?.id,
      tableIds: selectedTables.value,
      baseId: knowledge.currentBaseId ?? null,
    })
  } finally { busy.value = false }
}

function toggleTable(id: number) {
  selectedTables.value = selectedTables.value.includes(id)
    ? selectedTables.value.filter((x) => x !== id)
    : [...selectedTables.value, id]
}

onMounted(() => { load(); loadVision() })
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="多模态深度问答" subtitle="表格计算与查询、图片区域识别、图文知识联合推理" />

    <div class="card vision-bar">
      <div>
        <strong>视觉模型</strong>
        <span v-if="vision?.enabled" class="tag tag-green">已启用 · {{ vision.provider }} · {{ vision.model }}</span>
        <span v-else class="tag tag-amber">{{ vision?.reason || '演示模式' }}</span>
      </div>
      <span class="muted">配置 VISION_API_KEY / VISION_MODEL 后启用真正的视觉理解，OCR 作为辅助定位</span>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">结构化表格</div>
        <div class="section-sub">选择表格后可直接提问，如「求和」「按部门分组」「最高值」</div>
        <div v-for="t in tables" :key="t.id" class="table-option" :class="{ active: selectedTables.includes(t.id) }" @click="toggleTable(t.id)">
          <span>{{ t.name }}</span>
          <span class="meta">{{ t.rows?.length || 0 }} 行 · {{ t.headers?.length || 0 }} 列</span>
        </div>
        <div v-if="!tables.length" class="empty">暂无结构化表格，上传 Excel/Word/PDF 后自动抽取</div>
        <div v-if="selectedTables.length" class="preview-table">
          <TableViewer v-for="t in tables.filter(x => selectedTables.includes(x.id))" :key="t.id" :table="t" :max-rows="20" />
        </div>
      </div>

      <div class="card section">
        <div class="section-title">图片识别与区域问答</div>
        <div class="section-sub">上传图片后 OCR 识别，支持按文字区域定位与提问</div>
        <label class="upload">
          <input type="file" accept="image/*" class="hidden-input" @change="onUpload" />
          <span>{{ busy ? '处理中…' : '点击上传图片' }}</span>
        </label>
        <template v-if="image">
          <img :src="multimodalApi.imageUrl(image.id)" class="preview-image" />
          <div class="meta">识别 {{ image.bbox?.regions?.length || 0 }} 个区域 · 平均置信度 {{ (image.confidence * 100).toFixed(0) }}%</div>
          <div v-for="(r, i) in image.bbox?.regions || []" :key="i" class="region">
            <span class="tag">{{ i + 1 }}</span>
            <span>{{ r.text }}</span>
            <span class="conf">{{ (r.confidence * 100).toFixed(0) }}%</span>
          </div>
          <div v-if="!image.bbox?.regions?.length" class="empty">未启用 PaddleOCR，图片问答将仅基于上传描述</div>
        </template>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">提问</div>
      <div class="row">
        <input v-model="question" class="input" placeholder="例如：统计各部门人数总和 / 图片中提到的金额是多少 / 结合表格和知识库回答…" @keyup.enter="askHybrid" />
        <button class="btn" :disabled="busy || !selectedTables.length" @click="askTable">表格问答</button>
        <button class="btn" :disabled="busy || !image" @click="askImage">图片问答</button>
        <button class="btn btn-primary" :disabled="busy" @click="askHybrid">混合问答</button>
      </div>

      <div v-if="result" class="result">
        <div class="row-between">
          <strong>回答</strong>
          <div class="row">
            <span v-if="result.confidence" class="tag tag-green">置信度 {{ (result.confidence * 100).toFixed(0) }}%</span>
            <span v-if="result.model_used" class="tag tag-primary">{{ result.provider }} · {{ result.model }}</span>
            <span v-else-if="result.model" class="tag tag-gray">降级：{{ result.model }}</span>
          </div>
        </div>
        <div class="answer">{{ result.answer }}</div>
        <div v-if="result.regions?.length" class="regions">
          <strong>命中区域</strong>
          <div v-for="(r, i) in result.regions" :key="i" class="region"><span class="tag">{{ i + 1 }}</span>{{ r.text }}</div>
        </div>
        <div v-if="result.sources?.length" class="regions">
          <strong>知识来源</strong>
          <div v-for="(s, i) in result.sources" :key="i" class="region">{{ s.doc_name }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.vision-bar { display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; margin-bottom: 16px; gap: 12px; flex-wrap: wrap; }
.vision-bar strong { margin-right: 10px; }
.tag-primary { background: #eff6ff; color: var(--primary); }
.table-option { display: flex; justify-content: space-between; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; margin-bottom: 8px; cursor: pointer; font-size: 12px; }
.table-option.active { border-color: var(--primary); background: #eff6ff; }
.meta { color: var(--muted); font-size: 11px; }
.preview-table { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; }
.upload { display: grid; place-items: center; min-height: 120px; border: 2px dashed var(--border); border-radius: 9px; cursor: pointer; color: var(--muted); font-size: 13px; }
.upload:hover { border-color: var(--primary); color: var(--primary); }
.preview-image { width: 100%; max-height: 240px; object-fit: contain; background: #f8fafc; border-radius: 8px; margin-top: 12px; }
.region { display: flex; gap: 8px; align-items: center; padding: 6px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.conf { margin-left: auto; color: var(--muted); }
.result { margin-top: 16px; background: #f8fafc; border-radius: 9px; padding: 16px; }
.answer { white-space: pre-wrap; line-height: 1.8; font-size: 13px; margin-top: 10px; }
.regions { margin-top: 14px; border-top: 1px solid var(--border); padding-top: 10px; font-size: 12px; }
</style>

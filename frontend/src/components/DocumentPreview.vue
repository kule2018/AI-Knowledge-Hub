<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { collabApi, knowledgeApi, multimodalApi } from '../api'
import TableViewer from './TableViewer.vue'
import type { DocComment, DocumentPreview, TableData } from '../types'

const props = defineProps<{
  docId: number
  highlight?: string
  pageNo?: number | null
}>()
const emit = defineEmits<{ close: [] }>()

const data = ref<DocumentPreview | null>(null)
const loading = ref(false)
const error = ref('')
const activePage = ref<number | null>(null)
const keyword = ref(props.highlight || '')
const comments = ref<DocComment[]>([])
const commentText = ref('')
const activeTab = ref<'content' | 'comments'>('content')
const tables = ref<TableData[]>([])

async function loadTables() {
  tables.value = await multimodalApi.tables(props.docId)
}

async function loadComments() {
  comments.value = await collabApi.comments(props.docId)
}

async function addComment() {
  if (!commentText.value.trim()) return
  await collabApi.addComment(props.docId, { content: commentText.value, quote: keyword.value })
  commentText.value = ''
  await loadComments()
}

async function resolveComment(id: number) {
  await collabApi.resolveComment(id)
  await loadComments()
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [preview, commentRows, tableRows] = await Promise.all([
      knowledgeApi.preview(props.docId),
      collabApi.comments(props.docId),
      multimodalApi.tables(props.docId),
    ])
    data.value = preview
    comments.value = commentRows
    tables.value = tableRows
    activePage.value = props.pageNo ?? data.value.chunks.find((c) => c.page_no)?.page_no ?? null
  } catch (e: any) {
    error.value = e.message || '预览加载失败'
  } finally {
    loading.value = false
  }
}

watch(() => props.docId, load, { immediate: true })

const pages = computed(() => {
  const values = new Set<number>()
  for (const chunk of data.value?.chunks || []) {
    if (chunk.page_no) values.add(chunk.page_no)
  }
  return Array.from(values).sort((a, b) => a - b)
})

const visibleChunks = computed(() => {
  const chunks = data.value?.chunks || []
  const filtered = activePage.value ? chunks.filter((c) => c.page_no === activePage.value) : chunks
  return filtered.filter((c) => !keyword.value || c.content.includes(keyword.value))
})

function isHighlighted(text: string) {
  return Boolean(keyword.value && text.includes(keyword.value))
}
</script>

<template>
  <div class="overlay" @click.self="emit('close')">
    <div class="dialog">
      <div class="dialog-head">
        <div>
          <strong>{{ data?.doc.name || '文档预览' }}</strong>
          <span v-if="data">v{{ data.doc.version }} · {{ data.page_count || 1 }} 页/表 · {{ data.chunks.length }} 个片段</span>
        </div>
        <button class="btn btn-sm" @click="emit('close')">关闭</button>
      </div>

      <div v-if="loading" class="empty">加载中…</div>
      <div v-else-if="error" class="empty error-text">{{ error }}</div>
      <div v-else class="dialog-body">
        <div class="tabs">
          <button class="btn btn-sm" :class="{ 'btn-primary': activeTab === 'content' }" @click="activeTab = 'content'">正文</button>
          <button class="btn btn-sm" :class="{ 'btn-primary': activeTab === 'comments' }" @click="activeTab = 'comments'">评论 ({{ comments.length }})</button>
        </div>
        <div v-if="activeTab === 'comments'" class="comments">
          <div v-for="c in comments" :key="c.id" class="comment" :class="{ resolved: c.resolved }">
            <div class="row-between">
              <span>用户 #{{ c.user_id }} · {{ c.created_at?.slice(0, 16).replace('T', ' ') }}</span>
              <button class="btn btn-sm" @click="resolveComment(c.id)">{{ c.resolved ? '重新打开' : '标记解决' }}</button>
            </div>
            <div v-if="c.quote" class="quote">“{{ c.quote }}”</div>
            <div class="comment-text">{{ c.content }}</div>
          </div>
          <div v-if="!comments.length" class="empty">暂无评论</div>
          <div class="row">
            <input v-model="commentText" class="input" placeholder="写下评论，@同事请填写用户 ID" @keyup.enter="addComment" />
            <button class="btn btn-primary" @click="addComment">发表</button>
          </div>
        </div>
        <template v-else>
        <div v-if="tables.length" class="structured-tables">
          <div class="section-title">结构化表格（可查询 / 计算 / 导出）</div>
          <TableViewer v-for="table in tables" :key="table.id" :table="table" />
        </div>
        <div class="toolbar">
          <input v-model="keyword" class="input" placeholder="在文档中定位关键词" />
          <div class="page-tabs">
            <button class="btn btn-sm" :class="{ 'btn-primary': !activePage }" @click="activePage = null">全部</button>
            <button
              v-for="page in pages"
              :key="page"
              class="btn btn-sm"
              :class="{ 'btn-primary': activePage === page }"
              @click="activePage = page"
            >第 {{ page }} 页</button>
          </div>
        </div>
        <div class="chunks">
          <div
            v-for="chunk in visibleChunks"
            :key="chunk.id"
            class="chunk"
            :class="{ highlight: isHighlighted(chunk.content), table: chunk.content_type === 'table', image: chunk.content_type === 'image' }"
          >
            <div class="chunk-meta">
              <span v-if="chunk.page_no" class="tag">第 {{ chunk.page_no }} 页</span>
              <span v-if="chunk.content_type !== 'text'" class="tag tag-amber">{{ chunk.content_type === 'table' ? '表格' : '图片识别' }}</span>
              <span class="tag tag-gray">片段 {{ chunk.seq }}</span>
              <span v-if="chunk.bbox?.sheet" class="tag tag-gray">{{ chunk.bbox.sheet }}</span>
            </div>
            <pre v-if="chunk.content_type !== 'image'" class="chunk-content">{{ chunk.content }}</pre>
            <div v-else class="ocr-lines">
              <div v-for="(region, i) in chunk.bbox?.points || []" :key="i" class="ocr-line">
                <span class="ocr-index">{{ i + 1 }}</span>
                <span>{{ chunk.content.split('\n')[i] || '' }}</span>
              </div>
              <div v-if="!chunk.bbox?.points?.length" class="muted">{{ chunk.content }}</div>
            </div>
          </div>
          <div v-if="!visibleChunks.length" class="empty">当前筛选下没有内容</div>
        </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.overlay { position: fixed; inset: 0; background: rgba(15,23,42,.55); display: grid; place-items: center; z-index: 100; padding: 24px; }
.dialog { background: #fff; border-radius: 14px; width: min(860px, 100%); max-height: 88vh; display: flex; flex-direction: column; overflow: hidden; box-shadow: 0 24px 60px rgba(0,0,0,.2); }
.dialog-head { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; border-bottom: 1px solid var(--border); }
.dialog-head strong { display: block; font-size: 15px; }
.dialog-head span { color: var(--muted); font-size: 12px; }
.dialog-body { padding: 16px 20px; overflow: hidden; display: flex; flex-direction: column; gap: 12px; }
.toolbar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.toolbar .input { max-width: 280px; }
.page-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.chunks { overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
.chunk { border: 1px solid var(--border); border-radius: 9px; padding: 12px; }
.chunk.highlight { border-color: #fcd34d; background: #fffbeb; }
.chunk.table { border-left: 3px solid #8b5cf6; }
.chunk.image { border-left: 3px solid #0ea5e9; }
.chunk-meta { display: flex; gap: 6px; margin-bottom: 8px; }
.chunk-content { white-space: pre-wrap; font-family: inherit; font-size: 13px; line-height: 1.7; margin: 0; color: #334155; max-height: 260px; overflow-y: auto; }
.tabs { display: flex; gap: 8px; }
.comments { overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
.comment { border: 1px solid var(--border); border-radius: 8px; padding: 12px; font-size: 12px; }
.comment.resolved { opacity: .6; background: #f8fafc; }
.comment .row-between { color: var(--muted); margin-bottom: 8px; }
.quote { border-left: 3px solid var(--primary); background: #eff6ff; padding: 6px 10px; color: #475569; margin-bottom: 8px; }
.comment-text { line-height: 1.7; color: #334155; }
.structured-tables { margin-bottom: 14px; display: flex; flex-direction: column; gap: 10px; }
.structured-tables .section-title { margin-bottom: 0; }
.ocr-lines { display: flex; flex-direction: column; gap: 5px; }
.ocr-line { display: flex; gap: 8px; align-items: center; font-size: 12px; color: #334155; background: #f8fafc; padding: 5px 8px; border-radius: 5px; }
.ocr-index { color: var(--primary); font-weight: 600; }
.muted { color: var(--muted); font-size: 12px; }
</style>

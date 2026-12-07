<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import DocumentPreview from '../components/DocumentPreview.vue'
import { chatApi, collabApi, ticketApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { ChatMessage, Conversation, Source } from '../types'

const knowledge = useKnowledgeStore()
const conversations = ref<Conversation[]>([])
const current = ref<Conversation | null>(null)
const messages = ref<ChatMessage[]>([])
const question = ref('')
const loading = ref(false)
const error = ref('')
const rating = ref(0)
const feedbackReason = ref('')
const feedbackSent = ref(false)
const previewDoc = ref<number | null>(null)
const previewSource = ref<Source | null>(null)

const samples = [
  '员工离职需要办理哪些手续？',
  '年假如何计算？',
  'RAG 的加权检索和 RRF 是怎么工作的？',
  '文档上传后一直显示排队中怎么办？',
]
const baseLabel = computed(() => knowledge.currentName())

async function loadConversations() {
  conversations.value = await chatApi.conversations()
  if (!conversations.value.length) {
    await newChat()
    return
  }
  if (!current.value || !conversations.value.some((c) => c.id === current.value?.id)) {
    await openConversation(conversations.value[0].id)
  }
}

async function newChat() {
  const conv = await chatApi.create({
    title: '新对话',
    base_id: knowledge.currentBaseId ?? null,
  })
  conversations.value.unshift(conv)
  current.value = conv
  messages.value = []
  error.value = ''
}

async function openConversation(id: number) {
  const detail = await chatApi.get(id)
  current.value = detail
  messages.value = detail.messages
  error.value = ''
}

async function removeConversation(id: number) {
  await chatApi.remove(id)
  conversations.value = conversations.value.filter((c) => c.id !== id)
  if (current.value?.id === id) {
    current.value = null
    messages.value = []
    await loadConversations()
  }
}

async function ask(text?: string) {
  const value = (text ?? question.value).trim()
  if (!value || loading.value || !current.value) return
  question.value = ''
  loading.value = true
  error.value = ''
  rating.value = 0
  feedbackReason.value = ''
  feedbackSent.value = false
  messages.value.push({
    id: -Date.now(), conversation_id: current.value.id, role: 'user',
    content: value, sources: [], pipeline: [],
  })
  try {
    const answer = await chatApi.send(current.value.id, value)
    messages.value.push(answer)
    if (current.value.title === '新对话') {
      current.value.title = value.slice(0, 40)
      const item = conversations.value.find((c) => c.id === current.value?.id)
      if (item) item.title = current.value.title
    }
  } catch (e: any) {
    error.value = e.message || '查询失败'
  } finally {
    loading.value = false
  }
}

function onKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') ask()
}

function openPreview(source: Source) {
  previewDoc.value = source.doc_id
  previewSource.value = source
}

async function shareAnswer() {
  const last = [...messages.value].reverse().find((m) => m.role === 'assistant')
  const question = [...messages.value].reverse().find((m) => m.role === 'user')
  if (!last || !question) return
  const result = await collabApi.createShare({
    question: question.content, answer: last.content, sources: last.sources || [],
  })
  await navigator.clipboard.writeText(`${window.location.origin}/share/${result.token}`)
}

async function submitFeedback(createTicket: boolean) {
  const last = [...messages.value].reverse().find((m) => m.role === 'assistant')
  if (!last || !rating.value) return
  await ticketApi.createFeedback({
    trace_id: last.trace_id || '',
    question: [...messages.value].reverse().find((m) => m.role === 'user')?.content || '',
    rating: rating.value,
    reason: feedbackReason.value,
    correct_answer: '',
    create_ticket: createTicket,
    base_id: knowledge.currentBaseId,
  })
  feedbackSent.value = true
}

onMounted(loadConversations)
</script>

<template>
  <div>
    <div v-if="previewDoc" class="preview-wrap">
      <DocumentPreview
        :doc-id="previewDoc"
        :highlight="previewSource?.content?.slice(0, 24)"
        :page-no="previewSource?.page_no"
        @close="previewDoc = null"
      />
    </div>
    <PageHeader title="智能问答" subtitle="多轮会话 · 引用可回溯到原文页码" />

    <div class="chat-grid">
      <div class="card main-card">
        <div class="row-between">
          <div>
            <div class="section-title">{{ current?.title || '新对话' }}</div>
            <div class="section-sub">当前知识库：{{ baseLabel }} · 混合检索 + Weighted RRF + 精排</div>
          </div>
          <button class="btn btn-sm btn-primary" @click="newChat">新建会话</button>
        </div>

        <div class="messages">
          <div v-for="msg in messages" :key="msg.id" class="message" :class="msg.role">
            <div class="role">{{ msg.role === 'user' ? '我' : 'AI' }}</div>
            <div class="bubble">
              <div class="answer">{{ msg.content }}</div>
              <div v-if="msg.role === 'assistant' && msg.sources?.length" class="sources">
                <div
                  v-for="source in msg.sources"
                  :key="source.chunk_id"
                  class="source clickable"
                  @click="openPreview(source)"
                >
                  <span class="source-name">{{ source.doc_name }}</span>
                  <span v-if="source.page_no" class="tag">第 {{ source.page_no }} 页</span>
                  <span v-if="source.content_type !== 'text'" class="tag tag-amber">
                    {{ source.content_type === 'table' ? '表格' : '图片' }}
                  </span>
                  <span class="tag tag-gray">{{ source.score.toFixed(3) }}</span>
                  <button class="btn btn-sm">查看原文</button>
                </div>
              </div>
            </div>
          </div>
          <div v-if="loading" class="message assistant">
            <div class="role">AI</div>
            <div class="bubble"><span class="muted">检索并生成中…</span></div>
          </div>
          <div v-if="!messages.length" class="empty placeholder">输入问题开始多轮对话，回答可点击来源回溯原文</div>
        </div>

        <p v-if="error" class="error-text">{{ error }}</p>
        <div class="composer">
          <textarea
            v-model="question"
            class="textarea"
            placeholder="追问也可以，例如：上面提到的流程第二步需要哪些材料？"
            @keydown="onKeydown"
          />
          <div class="row-between actions">
            <span>Ctrl + Enter 快速发送</span>
            <button class="btn btn-primary" :disabled="loading || !current" @click="ask()">
              {{ loading ? '检索中…' : '发送问题' }}
            </button>
          </div>
        </div>

        <div v-if="messages.some(m => m.role === 'assistant')" class="feedback">
          <template v-if="!feedbackSent">
            <span>最近回答是否有帮助？</span>
            <button v-for="star in 5" :key="star" class="star" :class="{ on: star <= rating }" @click="rating = star">★</button>
            <input v-model="feedbackReason" class="input reason" placeholder="问题说明（可选）" />
            <button class="btn btn-sm" :disabled="!rating" @click="submitFeedback(false)">提交反馈</button>
            <button class="btn btn-sm btn-primary" :disabled="!rating" @click="submitFeedback(true)">反馈并建工单</button>
            <button class="btn btn-sm" @click="shareAnswer">分享回答</button>
          </template>
          <span v-else class="tag tag-green">感谢反馈，我们已记录</span>
        </div>
      </div>

      <div class="side">
        <div class="card section">
          <div class="section-title">历史会话</div>
          <div class="section-sub">点击继续之前的对话</div>
          <div v-for="conv in conversations" :key="conv.id" class="conv" :class="{ active: conv.id === current?.id }">
            <button class="conv-title" @click="openConversation(conv.id)">{{ conv.title }}</button>
            <button class="btn btn-sm btn-danger" @click="removeConversation(conv.id)">删</button>
          </div>
          <div v-if="!conversations.length" class="empty">暂无会话</div>
        </div>
        <div class="card section">
          <div class="section-title">示例问题</div>
          <button v-for="item in samples" :key="item" class="sample" @click="ask(item)">{{ item }}</button>
        </div>
        <div class="card section">
          <div class="section-title">检索说明</div>
          <div class="section-sub">BM25 与向量检索融合，精排后回填父块上下文。点击来源可打开原文并按页码定位。</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.preview-wrap { position: relative; z-index: 101; }
.chat-grid { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(260px, 1fr); gap: 16px; align-items: start; }
.main-card { padding: 22px; }
.messages { margin-top: 18px; max-height: 52vh; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; }
.message { display: flex; gap: 10px; }
.role { flex: 0 0 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; font-size: 12px; background: #eef2ff; color: #4338ca; }
.message.user .role { background: #ecfdf5; color: #047857; }
.bubble { flex: 1; min-width: 0; background: #f8fafc; border-radius: 10px; padding: 12px 14px; }
.message.user .bubble { background: #eff6ff; }
.answer { white-space: pre-wrap; line-height: 1.75; font-size: 13px; }
.sources { margin-top: 10px; display: flex; flex-direction: column; gap: 6px; }
.source { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; border: 1px solid var(--border); border-radius: 7px; padding: 7px 9px; background: #fff; font-size: 12px; }
.source-name { font-weight: 600; max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.source .btn { margin-left: auto; }
.composer { margin-top: 16px; border-top: 1px solid var(--border); padding-top: 14px; }
.actions { margin-top: 10px; color: var(--muted); font-size: 12px; }
.feedback { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; margin-top: 14px; font-size: 12px; color: var(--muted); }
.star { border: none; background: none; color: #cbd5e1; font-size: 18px; cursor: pointer; padding: 0 2px; }
.star.on { color: var(--amber); }
.reason { width: 190px; padding: 5px 8px; font-size: 12px; }
.placeholder { min-height: 120px; }
.side .section { margin-top: 0; margin-bottom: 16px; }
.sample { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 9px 11px; margin-bottom: 8px; cursor: pointer; font-size: 12px; color: #334155; }
.sample:hover { border-color: #bfdbfe; background: #eff6ff; }
.conv { display: flex; align-items: center; gap: 6px; border-radius: 7px; padding: 4px 6px; }
.conv.active { background: #eff6ff; }
.conv-title { flex: 1; text-align: left; border: none; background: none; cursor: pointer; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #334155; }
.muted { color: var(--muted); }
@media (max-width: 1000px) { .chat-grid { grid-template-columns: 1fr; } }
</style>

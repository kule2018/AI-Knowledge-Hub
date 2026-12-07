<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { reviewApi } from '../api'
import type { DocItem } from '../types'

type QueueItem = DocItem & {
  approval?: { instance_id: number; status: string; current_step: number; total_steps: number } | null
}
const status = ref('pending')
const items = ref<QueueItem[]>([])
const selected = ref<QueueItem | null>(null)
const note = ref('')
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const result = await reviewApi.queue(status.value)
  items.value = result.items
  if (!selected.value && items.value.length) selected.value = items.value[0]
}

async function decide(approved: boolean) {
  if (!selected.value) return
  await reviewApi.decide(selected.value.id, approved, note.value)
  note.value = ''
  selected.value = null
  await load()
  notify(approved ? '已审核通过，开始建立索引' : '已驳回发布申请')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="文档审核" subtitle="文档发布前的审核队列，通过后自动进入索引流水线" />
    <div class="grid grid-2 board">
      <div class="card section">
        <div class="row-between">
          <div>
            <div class="section-title">审核队列</div>
            <div class="section-sub">共 {{ items.length }} 条待处理</div>
          </div>
          <select v-model="status" class="select filter" @change="load">
            <option value="pending">待审核</option>
            <option value="in_approval">审批中</option>
            <option value="approved">已通过</option>
            <option value="rejected">已驳回</option>
          </select>
        </div>
        <button v-for="doc in items" :key="doc.id" class="item" :class="{ active: doc.id === selected?.id }" @click="selected = doc">
          <div class="row-between">
            <strong>{{ doc.name }}</strong>
            <span class="tag" :class="doc.review_status === 'approved' ? 'tag-green' : 'tag-amber'">{{ doc.review_status }}</span>
          </div>
          <div class="meta">v{{ doc.version }} · 提交于 {{ doc.submitted_at?.slice(0, 16).replace('T', ' ') || '-' }} · {{ doc.review_note || '暂无说明' }}</div>
          <div v-if="doc.approval" class="meta">
            多级审批：第 {{ doc.approval.current_step + 1 }} / {{ doc.approval.total_steps }} 级 · {{ doc.approval.status }}
          </div>
        </button>
        <div v-if="!items.length" class="empty">暂无{{ status === 'pending' ? '待审核文档' : '记录' }}</div>
      </div>

      <div class="card section">
        <template v-if="selected">
          <div class="section-title">{{ selected.name }}</div>
          <div class="section-sub">知识库 #{{ selected.base_id }} · 大小 {{ (selected.file_size / 1024).toFixed(1) }} KB</div>
          <div v-if="selected.approval" class="approval">
            <strong>多级审批中</strong>
            <span>当前第 {{ selected.approval.current_step + 1 }} 级，共 {{ selected.approval.total_steps }} 级 · {{ selected.approval.status }}</span>
          </div>
          <div class="preview">文档已上传，等待审核确认后方可被检索。通过后系统会自动解析并建立向量与关键词索引。</div>
          <div class="field">
            <label>审核意见</label>
            <textarea v-model="note" class="textarea" placeholder="填写审核意见，便于提交人修改" />
          </div>
          <div class="row" style="margin-top: 14px">
            <button class="btn btn-primary" @click="decide(true)">审核通过并发布</button>
            <button class="btn btn-danger" @click="decide(false)">驳回</button>
          </div>
        </template>
        <div v-else class="empty">选择一条审核记录查看详情</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.board .section { margin-top: 0; }
.filter { width: 120px; }
.item { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; }
.item:hover, .item.active { border-color: #bfdbfe; background: #eff6ff; }
.item strong { font-size: 12px; }
.meta { color: var(--muted); font-size: 11px; margin-top: 6px; }
.preview { background: #f8fafc; border-radius: 8px; padding: 14px; color: #475569; font-size: 12px; line-height: 1.7; margin: 14px 0; }
.approval { background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 12px; margin-top: 14px; font-size: 12px; }
.approval strong { display: block; margin-bottom: 4px; }
.approval span { color: #475569; }
</style>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { ticketApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { FeedbackItem, Ticket, TicketComment } from '../types'

const knowledge = useKnowledgeStore()
const tab = ref<'tickets' | 'feedbacks'>('tickets')
const tickets = ref<Ticket[]>([])
const feedbacks = ref<FeedbackItem[]>([])
const selected = ref<Ticket | null>(null)
const comments = ref<TicketComment[]>([])
const comment = ref('')
const toast = ref('')
const form = ref({ title: '', priority: 'normal', description: '' })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  tickets.value = await ticketApi.tickets()
  feedbacks.value = await ticketApi.feedbacks()
  if (!selected.value && tickets.value.length) await select(tickets.value[0])
}

async function select(ticket: Ticket) {
  selected.value = ticket
  comments.value = await ticketApi.comments(ticket.id)
}

async function changeStatus(status: string) {
  if (!selected.value) return
  const updated = await ticketApi.updateTicket(selected.value.id, { status })
  await select(updated)
  await load()
  notify(`工单状态已更新为 ${status}`)
}

async function addComment() {
  if (!selected.value || !comment.value.trim()) return
  await ticketApi.addComment(selected.value.id, comment.value)
  comment.value = ''
  await select(selected.value)
  notify('评论已添加')
}

async function create() {
  if (!form.value.title.trim()) return
  await ticketApi.createTicket({
    title: form.value.title,
    priority: form.value.priority,
    description: form.value.description,
    base_id: knowledge.currentBaseId,
  })
  form.value = { title: '', priority: 'normal', description: '' }
  await load()
  notify('工单已创建')
}

function tagClass(value: string) {
  if (['resolved', 'closed', 'high'].includes(value)) return 'tag tag-green'
  if (['processing', 'normal'].includes(value)) return 'tag tag-amber'
  return 'tag'
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="工单与反馈" subtitle="问答纠错、知识问题跟踪与处理闭环" />

    <div class="tabs">
      <button :class="{ active: tab === 'tickets' }" @click="tab = 'tickets'">工单 {{ tickets.length }}</button>
      <button :class="{ active: tab === 'feedbacks' }" @click="tab = 'feedbacks'">用户反馈 {{ feedbacks.length }}</button>
    </div>

    <div v-if="tab === 'tickets'" class="grid grid-2 board">
      <div class="card section">
        <div class="row-between">
          <div><div class="section-title">工单列表</div><div class="section-sub">来源：问答反馈 / 手动创建</div></div>
        </div>
        <div class="create">
          <input v-model="form.title" class="input" placeholder="新工单标题" />
          <select v-model="form.priority" class="select small"><option value="high">高</option><option value="normal">普通</option></select>
          <button class="btn btn-primary" @click="create">新建</button>
        </div>
        <button v-for="ticket in tickets" :key="ticket.id" class="ticket" :class="{ active: ticket.id === selected?.id }" @click="select(ticket)">
          <div class="row-between">
            <strong>{{ ticket.code }} {{ ticket.title }}</strong>
            <span :class="tagClass(ticket.status)">{{ ticket.status }}</span>
          </div>
          <div class="meta">{{ ticket.type }} · {{ ticket.source }} · {{ ticket.created_at.slice(5, 16) }}</div>
        </button>
        <div v-if="!tickets.length" class="empty">暂无工单</div>
      </div>

      <div class="card section">
        <template v-if="selected">
          <div class="row-between">
            <div>
              <div class="section-title">{{ selected.title }}</div>
              <div class="section-sub">{{ selected.code }} · {{ selected.description }}</div>
            </div>
            <select class="select small" :value="selected.status" @change="changeStatus(($event.target as HTMLSelectElement).value)">
              <option value="open">待处理</option>
              <option value="processing">处理中</option>
              <option value="resolved">已解决</option>
              <option value="closed">已关闭</option>
            </select>
          </div>
          <div class="row" style="margin: 12px 0">
            <span :class="tagClass(selected.priority)">{{ selected.priority }}</span>
            <span class="tag tag-gray">负责人 #{{ selected.assignee_id || '-' }}</span>
          </div>
          <div class="section-title small-title">处理评论</div>
          <div v-for="item in comments" :key="item.id" class="comment">
            <strong>#{{ item.user_id }}</strong><span>{{ item.content }}</span>
          </div>
          <div v-if="!comments.length" class="empty small">暂无评论</div>
          <div class="row" style="margin-top: 12px">
            <input v-model="comment" class="input" placeholder="输入处理备注…" @keyup.enter="addComment" />
            <button class="btn" @click="addComment">添加</button>
          </div>
        </template>
        <div v-else class="empty">选择工单查看详情</div>
      </div>
    </div>

    <div v-else class="card section">
      <table>
        <thead><tr><th>问题</th><th>评分</th><th>原因</th><th>期望答案</th><th>时间</th></tr></thead>
        <tbody>
          <tr v-for="item in feedbacks" :key="item.id">
            <td>{{ item.question }}</td>
            <td><span class="tag tag-amber">{{ item.rating }} 星</span></td>
            <td>{{ item.reason || '-' }}</td>
            <td>{{ item.correct_answer || '-' }}</td>
            <td>{{ item.created_at.slice(5, 16) }}</td>
          </tr>
          <tr v-if="!feedbacks.length"><td colspan="5" class="empty">暂无反馈</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.tabs { display: flex; gap: 6px; margin-bottom: 16px; }
.tabs button { border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 8px 14px; cursor: pointer; font-size: 13px; }
.tabs button.active { background: var(--primary); border-color: var(--primary); color: #fff; }
.board .section { margin-top: 0; }
.create { display: flex; gap: 8px; margin: 14px 0; }
.select.small { width: 90px; }
.ticket { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; }
.ticket:hover, .ticket.active { border-color: #bfdbfe; background: #eff6ff; }
.ticket strong { font-size: 12px; }
.meta { color: var(--muted); font-size: 11px; margin-top: 5px; }
.comment { border-bottom: 1px solid #f1f5f9; padding: 8px 0; font-size: 12px; }
.comment strong { margin-right: 8px; color: var(--primary); }
.small-title { margin: 14px 0 8px; }
.empty.small { padding: 12px; font-size: 11px; }
</style>

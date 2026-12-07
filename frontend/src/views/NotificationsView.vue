<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { notificationApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { NotificationItem, Subscription } from '../types'

const knowledge = useKnowledgeStore()
const selectedBase = ref<number | null>(null)
const subscriptions = ref<Subscription[]>([])
const notifications = ref<NotificationItem[]>([])
const onlyUnread = ref(false)
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  subscriptions.value = await notificationApi.subscriptions()
  notifications.value = await notificationApi.list(onlyUnread.value)
}

async function subscribe() {
  if (!selectedBase.value) return
  await notificationApi.subscribe(selectedBase.value)
  await load()
  notify('订阅成功，文档更新后将收到通知')
}

async function unsubscribe(baseId: number) {
  await notificationApi.unsubscribe(baseId)
  await load()
  notify('已取消订阅')
}

async function markRead(item: NotificationItem) {
  await notificationApi.markRead(item.id)
  await load()
}

async function readAll() {
  await notificationApi.readAll()
  await load()
  notify('全部消息已标记为已读')
}

function typeLabel(type: string) {
  return { document: '文档更新', wiki: 'Wiki 发布', ticket: '工单通知', system: '系统消息' }[type] || type
}

onMounted(async () => {
  await knowledge.loadBases()
  selectedBase.value = knowledge.currentBaseId
  await load()
})
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="消息中心" subtitle="订阅知识库变更，接收文档索引与 Wiki 发布通知" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">知识库订阅</div>
        <div class="section-sub">订阅后，所选知识库的文档或 Wiki 更新会生成站内消息</div>
        <div class="row">
          <select v-model="selectedBase" class="select">
            <option :value="null">选择知识库</option>
            <option v-for="base in knowledge.bases" :key="base.id" :value="base.id">{{ base.name }}</option>
          </select>
          <button class="btn btn-primary" @click="subscribe">订阅</button>
        </div>
        <div class="sub-list">
          <div v-for="item in subscriptions" :key="item.id" class="sub">
            <span>#{{ item.base_id }} · {{ knowledge.bases.find((b) => b.id === item.base_id)?.name || '知识库' }}</span>
            <button class="btn btn-sm btn-danger" @click="unsubscribe(item.base_id)">取消</button>
          </div>
          <div v-if="!subscriptions.length" class="empty">尚未订阅任何知识库</div>
        </div>
      </div>

      <div class="card section">
        <div class="row-between">
          <div>
            <div class="section-title">我的消息</div>
            <div class="section-sub">共 {{ notifications.length }} 条</div>
          </div>
          <div class="row">
            <label class="check"><input v-model="onlyUnread" type="checkbox" @change="load" /> 仅未读</label>
            <button class="btn btn-sm" @click="readAll">全部已读</button>
          </div>
        </div>
        <div v-for="item in notifications" :key="item.id" class="notice" :class="{ read: item.is_read }" @click="markRead(item)">
          <div class="row-between">
            <strong>{{ item.title }}</strong>
            <span class="tag" :class="item.is_read ? 'tag-gray' : ''">{{ typeLabel(item.type) }}</span>
          </div>
          <p>{{ item.content }}</p>
          <small>{{ item.created_at.slice(5, 16) }}</small>
        </div>
        <div v-if="!notifications.length" class="empty">暂无消息</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sub-list, .notice { margin-top: 14px; }
.sub { display: flex; align-items: center; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.check { color: var(--muted); font-size: 11px; white-space: nowrap; }
.notice { border: 1px solid var(--border); border-left: 3px solid var(--primary); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; cursor: pointer; }
.notice.read { border-left-color: #cbd5e1; opacity: .7; }
.notice strong { font-size: 12px; }
.notice p { color: #475569; font-size: 12px; margin: 6px 0; }
.notice small { color: var(--muted); font-size: 10px; }
</style>

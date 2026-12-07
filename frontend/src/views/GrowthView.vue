<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { growthApi, ticketApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { PublicPortal, Ticket } from '../types'

const knowledge = useKnowledgeStore()
const portals = ref<PublicPortal[]>([])
const tickets = ref<Ticket[]>([])
const toast = ref('')
const portalForm = ref({ slug: '', name: '', base_ids: [] as number[], domain: '' })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  portals.value = await growthApi.portals()
  tickets.value = await ticketApi.tickets()
}

async function createPortal() {
  if (!portalForm.value.slug || !portalForm.value.name) return
  await growthApi.createPortal(portalForm.value)
  portalForm.value = { slug: '', name: '', base_ids: [], domain: '' }
  await load()
  notify('门户已创建')
}

async function publishTicket(ticket: Ticket) {
  if (!knowledge.currentBaseId) { notify('请先选择知识库'); return }
  await growthApi.ticketToKnowledge(ticket.id, {
    base_id: knowledge.currentBaseId,
    answer: ticket.resolution,
  })
  notify('已沉淀为知识文档')
}

async function copyUrl(slug: string) {
  const url = `${window.location.origin}/api/v1/growth/portal/${slug}`
  await navigator.clipboard.writeText(url)
  notify('门户地址已复制')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="增长与对外门户" subtitle="工单沉淀为知识，并将知识库发布为公开帮助中心" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建知识门户</div>
        <div class="section-sub">选择一个或多个知识库，生成对外可访问的门户</div>
        <div class="field"><label>门户标识</label><input v-model="portalForm.slug" class="input" placeholder="例如：help-center" /></div>
        <div class="field"><label>门户名称</label><input v-model="portalForm.name" class="input" placeholder="例如：产品帮助中心" /></div>
        <div class="field"><label>绑定知识库 ID（逗号分隔）</label>
          <input
            class="input"
            :value="portalForm.base_ids.join(', ')"
            placeholder="1, 2"
            @input="portalForm.base_ids = ($event.target as HTMLInputElement).value.split(/[,，]/).map(x => Number(x.trim())).filter(Boolean)"
          />
        </div>
        <div class="field"><label>自定义域名（可选）</label><input v-model="portalForm.domain" class="input" placeholder="help.example.com" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createPortal">创建门户</button>
      </div>

      <div class="card section">
        <div class="section-title">已发布门户</div>
        <div v-for="p in portals" :key="p.id" class="portal">
          <div class="row-between"><strong>{{ p.name }}</strong><span :class="p.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ p.enabled ? '已启用' : '已停用' }}</span></div>
          <div class="meta">/p/{{ p.slug }} · 绑定 {{ p.base_ids.length }} 个知识库</div>
          <button class="btn btn-sm" style="margin-top:8px" @click="copyUrl(p.slug)">复制访问地址</button>
        </div>
        <div v-if="!portals.length" class="empty">暂无门户</div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">工单沉淀为知识</div>
      <div class="section-sub">将已解决工单一键转成知识文档，避免同类问题重复提问</div>
      <table>
        <thead><tr><th>工单</th><th>类型</th><th>状态</th><th>解决方案</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="t in tickets" :key="t.id">
            <td>{{ t.title }}</td><td>{{ t.type }}</td><td>{{ t.status }}</td>
            <td class="clamp">{{ t.resolution || '-' }}</td>
            <td><button class="btn btn-sm btn-primary" :disabled="t.status !== 'resolved'" @click="publishTicket(t)">沉淀为知识</button></td>
          </tr>
          <tr v-if="!tickets.length"><td colspan="5" class="empty">暂无工单</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.portal { border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.meta { color: var(--muted); font-size: 11px; margin-top: 6px; }
.clamp { max-width: 360px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>

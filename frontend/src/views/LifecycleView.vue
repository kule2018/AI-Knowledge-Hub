<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { LifecycleDoc } from '../types'

const docs = ref<LifecycleDoc[]>([])
const toast = ref('')
const filter = ref('all')

const filtered = computed(() => {
  if (filter.value === 'all') return docs.value
  return docs.value.filter((d) => d.lifecycle_status === filter.value)
})

const stats = computed(() => ({
  total: docs.value.length,
  active: docs.value.filter((d) => d.lifecycle_status === 'active').length,
  expired: docs.value.filter((d) => d.lifecycle_status === 'expired').length,
  archived: docs.value.filter((d) => d.lifecycle_status === 'archived').length,
}))

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  docs.value = await enterpriseApi.lifecycle()
}

async function update(doc: LifecycleDoc, field: 'owner_id' | 'expires_at' | 'lifecycle_status', value: any) {
  const body: any = { lifecycle_status: doc.lifecycle_status, owner_id: doc.owner_id, expires_at: doc.expires_at }
  body[field] = value
  await enterpriseApi.updateLifecycle(doc.id, body)
  await load()
  notify('生命周期信息已更新')
}

async function archive(doc: LifecycleDoc) {
  await enterpriseApi.archiveDoc(doc.id)
  await load()
  notify('文档已归档')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="知识生命周期治理" subtitle="责任人、有效期、过期提醒与自动归档" />

    <div class="grid grid-4">
      <div class="card stat"><div class="label">文档总数</div><div class="value">{{ stats.total }}</div></div>
      <div class="card stat"><div class="label">生效中</div><div class="value" style="color:var(--green)">{{ stats.active }}</div></div>
      <div class="card stat"><div class="label">已过期</div><div class="value" style="color:var(--red)">{{ stats.expired }}</div></div>
      <div class="card stat"><div class="label">已归档</div><div class="value" style="color:var(--muted)">{{ stats.archived }}</div></div>
    </div>

    <div class="card section">
      <div class="row-between" style="margin-bottom:14px">
        <div>
          <div class="section-title">文档清单</div>
          <div class="section-sub">后台定时任务每 60 秒扫描过期文档并触发归档提醒</div>
        </div>
        <div class="row">
          <button v-for="f in ['all', 'active', 'expired', 'archived']" :key="f" class="btn btn-sm" :class="{ 'btn-primary': filter === f }" @click="filter = f">
            {{ { all: '全部', active: '生效', expired: '已过期', archived: '已归档' }[f] }}
          </button>
        </div>
      </div>
      <table>
        <thead><tr><th>文档</th><th>责任人</th><th>有效期至</th><th>最近访问</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="doc in filtered" :key="doc.id">
            <td><strong>{{ doc.name }}</strong></td>
            <td>
              <input class="input compact" type="number" :value="doc.owner_id ?? ''" placeholder="用户 ID"
                @change="update(doc, 'owner_id', ($event.target as HTMLInputElement).value ? Number(($event.target as HTMLInputElement).value) : null)" />
            </td>
            <td>
              <input class="input compact" type="date" :value="doc.expires_at?.slice(0, 10) || ''"
                @change="update(doc, 'expires_at', ($event.target as HTMLInputElement).value || null)" />
            </td>
            <td>{{ doc.last_accessed_at?.slice(0, 10) || '从未' }}</td>
            <td>
              <select class="select compact" :value="doc.lifecycle_status" @change="update(doc, 'lifecycle_status', ($event.target as HTMLSelectElement).value)">
                <option value="active">生效</option><option value="expired">已过期</option><option value="archived">已归档</option>
              </select>
            </td>
            <td><button class="btn btn-sm btn-danger" :disabled="doc.lifecycle_status === 'archived'" @click="archive(doc)">归档</button></td>
          </tr>
          <tr v-if="!filtered.length"><td colspan="6" class="empty">暂无文档</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.input.compact, .select.compact { width: 130px; padding: 6px 8px; font-size: 12px; }
</style>

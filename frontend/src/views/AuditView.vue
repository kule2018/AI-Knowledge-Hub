<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { auditApi } from '../api'
import type { AuditItem } from '../types'

const logs = ref<AuditItem[]>([])
const keyword = ref('')

const filtered = computed(() =>
  logs.value.filter((item) =>
    !keyword.value ||
    item.action.includes(keyword.value) ||
    item.target_type.includes(keyword.value) ||
    item.target_id.includes(keyword.value)
  )
)

const actionLabel: Record<string, string> = {
  login: '登录', register: '注册', upload_document: '上传文档',
  delete_document: '删除文档', reindex: '重建索引', review_document: '文档审核',
  create_ticket: '创建工单', update_ticket: '更新工单', review_wiki: 'Wiki 审核',
  update_acl: '修改 ACL', create_api_key: '签发 API 密钥', revoke_api_key: '撤销密钥',
}

onMounted(async () => {
  logs.value = await auditApi.logs()
})
</script>

<template>
  <div>
    <PageHeader title="审计日志" subtitle="记录身份、知识、权限与工单操作，支持追溯" />
    <div class="card section">
      <div class="row">
        <input v-model="keyword" class="input search" placeholder="搜索动作、对象类型或 ID" />
        <span class="tag tag-gray">共 {{ filtered.length }} 条</span>
      </div>
      <table>
        <thead><tr><th>动作</th><th>对象</th><th>对象 ID</th><th>详情</th><th>操作人</th><th>时间</th></tr></thead>
        <tbody>
          <tr v-for="item in filtered" :key="item.id">
            <td><span class="tag">{{ actionLabel[item.action] || item.action }}</span></td>
            <td>{{ item.target_type || '-' }}</td>
            <td>{{ item.target_id || '-' }}</td>
            <td class="detail">{{ Object.keys(item.detail || {}).length ? JSON.stringify(item.detail) : '-' }}</td>
            <td>#{{ item.user_id || '-' }}</td>
            <td>{{ item.created_at.replace('T', ' ').slice(0, 19) }}</td>
          </tr>
          <tr v-if="!filtered.length"><td colspan="6" class="empty">暂无审计记录</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.search { width: 300px; }
.detail { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--muted); font-size: 11px; }
</style>

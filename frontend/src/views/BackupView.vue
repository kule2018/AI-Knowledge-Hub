<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { BackupSnapshot } from '../types'

const snapshots = ref<BackupSnapshot[]>([])
const toast = ref('')
const importKey = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  snapshots.value = await enterpriseApi.backups()
}

async function exportBackup() {
  await enterpriseApi.exportBackup()
  await load()
  notify('备份快照已生成')
}

async function importBackup() {
  if (!importKey.value.trim()) return
  const result = await enterpriseApi.importBackup(importKey.value.trim())
  importKey.value = ''
  await load()
  notify(`导入完成，恢复 ${result.documents} 篇文档`)
}

async function download(key: string, name: string) {
  const token = localStorage.getItem('kh_token')
  const response = await fetch(`/api/v1/enterprise/backups/download?file_key=${encodeURIComponent(key)}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!response.ok) { notify('下载失败'); return }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${name}.json`
  link.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="导入导出与备份" subtitle="工作空间 JSON 快照、环境迁移与灾备恢复" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建备份</div>
        <div class="section-sub">导出当前工作空间的知识库、文档、分类标签等核心数据</div>
        <button class="btn btn-primary" @click="exportBackup">立即生成快照</button>
        <div class="notice">备份文件保存在服务端存储目录，可通过文件密钥导入恢复。</div>
      </div>

      <div class="card section">
        <div class="section-title">导入恢复</div>
        <div class="section-sub">输入备份文件密钥，将文档数据恢复到当前工作空间</div>
        <div class="field"><label>文件密钥（file_key）</label><input v-model="importKey" class="input" placeholder="backups/xxx.json" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="importBackup">开始导入</button>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">备份记录</div>
      <table>
        <thead><tr><th>名称</th><th>文件密钥</th><th>大小</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="snap in snapshots" :key="snap.id">
            <td>{{ snap.name }}</td>
            <td class="mono" style="font-size:11px">{{ snap.file_key }}</td>
            <td>{{ ((snap.size || 0) / 1024).toFixed(1) }} KB</td>
            <td><span :class="snap.status === 'completed' ? 'tag tag-green' : 'tag tag-amber'">{{ snap.status }}</span></td>
            <td>{{ snap.created_at?.slice(0, 16).replace('T', ' ') }}</td>
            <td><button class="btn btn-sm" @click="download(snap.file_key, snap.name)">下载</button></td>
          </tr>
          <tr v-if="!snapshots.length"><td colspan="6" class="empty">暂无备份记录</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.notice { margin-top: 14px; padding: 12px; background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; color: #92400e; font-size: 12px; line-height: 1.6; }
</style>

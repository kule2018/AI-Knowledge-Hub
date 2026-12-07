<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import StatCard from '../components/StatCard.vue'
import { knowledgeApi, taxonomyApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { Category, DocItem, DocumentVersion } from '../types'

const knowledge = useKnowledgeStore()
const stats = ref({ base_count: 0, visible_docs: 0, indexed_docs: 0, chunk_count: 0 })
const docs = ref<DocItem[]>([])
const newBase = ref('')
const toast = ref('')
const fileInput = ref<HTMLInputElement | null>(null)
const versionDoc = ref<DocItem | null>(null)
const versions = ref<DocumentVersion[]>([])
const categories = ref<Category[]>([])
const uploadTags = ref('')
const uploadCategory = ref<number | null>(null)

function notify(message: string) {
  toast.value = message
  window.setTimeout(() => (toast.value = ''), 2800)
}

async function load() {
  stats.value = await knowledgeApi.stats()
  const result = await knowledgeApi.documents(knowledge.currentBaseId)
  docs.value = result.items
}

onMounted(async () => {
  await knowledge.loadBases()
  categories.value = await taxonomyApi.categories()
  await load()
})

watch(() => knowledge.currentBaseId, load)

async function createBase() {
  if (!newBase.value.trim()) return
  await knowledgeApi.createBase(newBase.value.trim())
  newBase.value = ''
  await knowledge.loadBases()
  await load()
  notify('知识库已创建')
}

function pickFile() {
  if (!knowledge.currentBaseId) {
    notify('请先选择一个知识库')
    return
  }
  fileInput.value?.click()
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !knowledge.currentBaseId) return
  await knowledgeApi.upload(knowledge.currentBaseId, file, uploadTags.value, uploadCategory.value)
  input.value = ''
  await load()
  notify('文档已上传，等待审核通过后建立索引')
}

async function reindex(doc: DocItem) {
  await knowledgeApi.reindex(doc.id)
  await load()
  notify('已加入重建索引队列')
}

async function remove(doc: DocItem) {
  await knowledgeApi.removeDocument(doc.id)
  await load()
  notify('文档已删除')
}

async function openVersions(doc: DocItem) {
  versionDoc.value = doc
  versions.value = await knowledgeApi.versions(doc.id)
}

async function restore(versionId: number) {
  if (!versionDoc.value) return
  await knowledgeApi.restoreVersion(versionDoc.value.id, versionId)
  versionDoc.value = null
  await load()
  notify('版本已回滚，正在重建索引')
}

async function deleteBase(id: number) {
  await knowledgeApi.deleteBase(id)
  knowledge.setBase(null)
  await knowledge.loadBases()
  await load()
  notify('知识库已删除')
}

function statusClass(status: string) {
  if (status === 'indexed') return 'tag tag-green'
  if (status === 'failed') return 'tag tag-red'
  if (status === 'pending' || status === 'processing') return 'tag tag-amber'
  return 'tag tag-gray'
}

function statusLabel(status: string) {
  return { indexed: '已索引', failed: '失败', pending: '排队中', processing: '解析中' }[status] || status
}

function sizeLabel(bytes: number) {
  return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`
}
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="文档管理" subtitle="上传企业文档，查看解析状态并管理知识库" />

    <div class="grid grid-4">
      <StatCard label="知识库数量" :value="stats.base_count" hint="当前账户可见" />
      <StatCard label="可见文档" :value="stats.visible_docs" hint="受 ACL 控制" />
      <StatCard label="已索引文档" :value="stats.indexed_docs" hint="可被检索" />
      <StatCard label="知识分块" :value="stats.chunk_count" hint="Parent-Child Chunk" />
    </div>

    <div class="card section">
      <div class="row-between">
        <div>
          <div class="section-title">知识库</div>
          <div class="section-sub">产品常见问题、账号与工单说明</div>
        </div>
        <div class="row">
          <input v-model="newBase" class="input base-input" placeholder="新知识库名称" @keyup.enter="createBase" />
          <button class="btn btn-primary" @click="createBase">新建知识库</button>
        </div>
      </div>
      <div class="base-list">
        <div
          v-for="base in knowledge.bases"
          :key="base.id"
          class="base-row"
          :class="{ selected: base.id === knowledge.currentBaseId }"
          @click="knowledge.setBase(base.id)"
        >
          <span class="base-dot">▦</span>
          <div class="base-info">
            <strong>{{ base.name }}</strong>
            <span>{{ base.description || '暂无描述' }}</span>
          </div>
          <button class="btn btn-sm btn-danger" @click.stop="deleteBase(base.id)">删除</button>
        </div>
        <div v-if="!knowledge.bases.length" class="empty">暂无知识库，请先创建一个</div>
      </div>
    </div>

    <div class="card section">
      <div class="row-between">
        <div>
          <div class="section-title">文档管理</div>
          <div class="section-sub">支持 PDF、DOCX、PPTX、XLSX、TXT、Markdown、CSV</div>
        </div>
        <div class="row">
          <select v-model="uploadCategory" class="select compact">
            <option :value="null">未分类</option>
            <option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option>
          </select>
          <input v-model="uploadTags" class="input compact" placeholder="标签，逗号分隔" />
          <button class="btn btn-primary" @click="pickFile">↑ 上传文档</button>
        </div>
        <input ref="fileInput" class="hidden-input" type="file" @change="onFileChange" />
      </div>
      <table>
        <thead>
          <tr><th>文件名称</th><th>处理状态</th><th>大小</th><th>上传时间</th><th>操作</th></tr>
        </thead>
        <tbody>
          <tr v-for="doc in docs" :key="doc.id">
            <td><span class="file-icon">▤</span>{{ doc.name }} <span class="tag tag-gray">v{{ doc.version }}</span></td>
            <td><span :class="statusClass(doc.status)">{{ statusLabel(doc.status) }}</span></td>
            <td>{{ sizeLabel(doc.file_size) }}</td>
            <td>{{ doc.created_at.replace('T', ' ').slice(0, 19) }}</td>
            <td>
              <div class="row">
                <button class="btn btn-sm" @click="openVersions(doc)">版本</button>
                <button class="btn btn-sm" @click="reindex(doc)">重建索引</button>
                <button class="btn btn-sm btn-danger" @click="remove(doc)">删除</button>
              </div>
            </td>
          </tr>
          <tr v-if="!docs.length">
            <td colspan="5" class="empty">暂无文档，请选择一个知识库后上传</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="versionDoc" class="modal" @click.self="versionDoc = null">
      <div class="card modal-card">
        <div class="row-between">
          <div>
            <div class="section-title">版本历史 · {{ versionDoc.name }}</div>
            <div class="section-sub">当前版本 v{{ versionDoc.version }}</div>
          </div>
          <button class="btn btn-sm" @click="versionDoc = null">关闭</button>
        </div>
        <table>
          <thead><tr><th>版本</th><th>大小</th><th>说明</th><th>归档时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="version in versions" :key="version.id">
              <td>v{{ version.version }}</td>
              <td>{{ sizeLabel(version.file_size) }}</td>
              <td>{{ version.note || '-' }}</td>
              <td>{{ version.created_at.slice(0, 16).replace('T', ' ') }}</td>
              <td><button class="btn btn-sm" @click="restore(version.id)">回滚</button></td>
            </tr>
            <tr v-if="!versions.length"><td colspan="5" class="empty">暂无历史版本</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.base-input { width: 200px; }
.base-list { display: flex; flex-direction: column; gap: 8px; }
.base-row { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; cursor: pointer; }
.base-row:hover { background: #f8fafc; }
.base-row.selected { border-color: #bfdbfe; background: #eff6ff; }
.base-dot { width: 26px; height: 26px; border-radius: 6px; background: #e0e7ff; color: #4f46e5; display: grid; place-items: center; }
.base-info { flex: 1; display: flex; flex-direction: column; }
.base-info strong { font-size: 13px; font-weight: 600; }
.base-info span { color: var(--muted); font-size: 11px; }
.file-icon { color: var(--primary); margin-right: 8px; }
.modal { position: fixed; inset: 0; background: rgba(15,23,42,.4); display: grid; place-items: center; z-index: 50; }
.modal-card { width: 720px; max-width: calc(100vw - 40px); padding: 20px; }
.select.compact, .input.compact { width: auto; min-width: 120px; padding: 7px 9px; font-size: 12px; }
</style>

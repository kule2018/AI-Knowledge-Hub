<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { knowledgeApi, wikiApi } from '../api'
import type { DocItem, WikiPage } from '../types'

const pages = ref<WikiPage[]>([])
const docs = ref<DocItem[]>([])
const selectedId = ref<number | null>(null)
const selectedDoc = ref<number | null>(null)
const statusFilter = ref('')
const toast = ref('')

const selected = computed(() => pages.value.find((page) => page.id === selectedId.value) || null)

function notify(message: string) {
  toast.value = message
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const result = await wikiApi.pages(statusFilter.value || undefined)
  pages.value = result.items
  if (!selectedId.value && pages.value.length) selectedId.value = pages.value[0].id
  docs.value = (await knowledgeApi.documents()).items
}

onMounted(load)

async function generate() {
  if (!selectedDoc.value) {
    notify('请先选择来源文档')
    return
  }
  const page = await wikiApi.generate(selectedDoc.value)
  selectedId.value = page.id
  await load()
  notify('知识页面已生成，等待审核')
}

async function publish(page: WikiPage) {
  await wikiApi.update(page.id, { status: 'published', review_note: '审核通过，已发布' })
  await load()
  notify('页面已审核发布')
}

async function refresh(page: WikiPage) {
  const result: any = await wikiApi.refresh(page.id)
  await load()
  notify(result.updated ? '已追加增量更新章节' : '源文档暂无新版本')
}
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="LLM Wiki" subtitle="知识页面自动生成、知识关联、审核与增量更新" />

    <div class="wiki-grid">
      <div class="card section list-panel">
        <div class="row-between">
          <div>
            <div class="section-title">知识页面</div>
            <div class="section-sub">共 {{ pages.length }} 个页面</div>
          </div>
          <select v-model="statusFilter" class="select filter" @change="load">
            <option value="">全部状态</option>
            <option value="draft">草稿</option>
            <option value="published">已发布</option>
          </select>
        </div>
        <div class="generate">
          <select v-model="selectedDoc" class="select">
            <option :value="null">选择来源文档</option>
            <option v-for="doc in docs" :key="doc.id" :value="doc.id">{{ doc.name }}</option>
          </select>
          <button class="btn btn-primary" @click="generate">生成页面</button>
        </div>
        <button
          v-for="page in pages"
          :key="page.id"
          class="page-item"
          :class="{ active: page.id === selectedId }"
          @click="selectedId = page.id"
        >
          <div class="row-between">
            <strong>{{ page.title }}</strong>
            <span :class="page.status === 'published' ? 'tag tag-green' : 'tag tag-amber'">
              {{ page.status === 'published' ? '已发布' : '草稿' }}
            </span>
          </div>
          <p>{{ page.summary.slice(0, 70) }}{{ page.summary.length > 70 ? '……' : '' }}</p>
          <span class="version">v{{ page.version }} · 来源 v{{ page.source_version }}</span>
        </button>
        <div v-if="!pages.length" class="empty">暂无 Wiki 页面，请选择文档生成</div>
      </div>

      <div class="card section detail-panel">
        <template v-if="selected">
          <div class="row-between">
            <div>
              <div class="section-title">{{ selected.title }}</div>
              <div class="section-sub">关联页面：{{ selected.linked_page_ids.join('、') || '无' }} · {{ selected.review_note }}</div>
            </div>
            <div class="row">
              <button class="btn" @click="refresh(selected)">增量刷新</button>
              <button v-if="selected.status !== 'published'" class="btn btn-primary" @click="publish(selected)">审核发布</button>
            </div>
          </div>
          <pre class="content">{{ selected.content }}</pre>
        </template>
        <div v-else class="empty">选择一个页面查看内容</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.wiki-grid { display: grid; grid-template-columns: minmax(280px, 1fr) minmax(0, 1.6fr); gap: 16px; align-items: start; }
.list-panel, .detail-panel { margin-top: 0; }
.filter { width: 120px; }
.generate { display: flex; gap: 8px; margin: 14px 0; }
.page-item { display: block; width: 100%; text-align: left; border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 11px 12px; margin-bottom: 8px; cursor: pointer; }
.page-item:hover, .page-item.active { border-color: #bfdbfe; background: #eff6ff; }
.page-item strong { font-size: 13px; }
.page-item p { color: var(--muted); font-size: 11px; line-height: 1.6; margin: 6px 0; }
.page-item .version { color: #94a3b8; font-size: 10px; }
.content { white-space: pre-wrap; font-family: inherit; font-size: 13px; line-height: 1.8; background: #f8fafc; border-radius: 8px; padding: 18px; max-height: 620px; overflow: auto; }
@media (max-width: 1000px) { .wiki-grid { grid-template-columns: 1fr; } }
</style>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { collabApi, knowledgeApi, searchApi, taxonomyApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { Category, Favorite, SearchHit, Tag } from '../types'

const knowledge = useKnowledgeStore()
const query = ref('')
const hits = ref<SearchHit[]>([])
const favorites = ref<Favorite[]>([])
const categories = ref<Category[]>([])
const tags = ref<Tag[]>([])
const selectedTags = ref<string[]>([])
const categoryId = ref<number | null>(null)
const tab = ref<'results' | 'favorites'>('results')
const loading = ref(false)

async function run() {
  if (!query.value.trim()) return
  loading.value = true
  try {
    hits.value = await searchApi.search({
      query: query.value,
      base_id: knowledge.currentBaseId,
      tags: selectedTags.value,
      category_id: categoryId.value,
      top_k: 20,
    })
    collabApi.recordSearch(query.value, hits.value.length).catch(() => {})
  } finally {
    loading.value = false
  }
}

async function loadFavorites() {
  favorites.value = await searchApi.favorites()
}

async function favorite(hit: SearchHit) {
  await searchApi.addFavorite({ doc_id: hit.doc_id, chunk_id: hit.chunk_id, title: hit.doc_name })
  await loadFavorites()
}

async function removeFavorite(id: number) {
  await searchApi.removeFavorite(id)
  await loadFavorites()
}

onMounted(async () => {
  await knowledge.loadBases()
  categories.value = await taxonomyApi.categories()
  tags.value = await taxonomyApi.tags()
  await loadFavorites()
})
</script>

<template>
  <div>
    <PageHeader title="全局搜索与收藏" subtitle="按知识库、分类、标签过滤检索，并收藏高频参考片段" />
    <div class="card section">
      <div class="row">
        <input v-model="query" class="input" placeholder="输入关键词，例如：年假、权限、RRF" @keyup.enter="run" />
        <button class="btn btn-primary" :disabled="loading" @click="run">搜索</button>
      </div>
      <div class="filters">
        <select v-model="categoryId" class="select compact">
          <option :value="null">全部分类</option>
          <option v-for="item in categories" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
        <button
          v-for="tag in tags"
          :key="tag.id"
          class="btn btn-sm"
          :class="{ 'btn-primary': selectedTags.includes(tag.name) }"
          @click="selectedTags = selectedTags.includes(tag.name) ? selectedTags.filter(t => t !== tag.name) : [...selectedTags, tag.name]"
        >{{ tag.name }}</button>
      </div>
    </div>

    <div class="tabs">
      <button :class="{ active: tab === 'results' }" @click="tab = 'results'">搜索结果 {{ hits.length }}</button>
      <button :class="{ active: tab === 'favorites' }" @click="tab = 'favorites'">我的收藏 {{ favorites.length }}</button>
    </div>

    <div v-if="tab === 'results'" class="card section">
      <div v-for="hit in hits" :key="hit.chunk_id" class="hit">
        <div class="row-between">
          <div>
            <strong>{{ hit.doc_name }}</strong>
            <span class="tag tag-gray">#{{ hit.chunk_id }}</span>
            <span v-for="tag in hit.tags" :key="tag" class="tag">{{ tag }}</span>
          </div>
          <div class="row">
            <span class="score">{{ hit.score.toFixed(3) }}</span>
            <button class="btn btn-sm" @click="favorite(hit)">收藏</button>
          </div>
        </div>
        <p>{{ hit.snippet }}</p>
      </div>
      <div v-if="!hits.length" class="empty">输入关键词开始搜索</div>
    </div>

    <div v-else class="card section">
      <div v-for="item in favorites" :key="item.id" class="hit">
        <div class="row-between">
          <strong>{{ item.title }}</strong>
          <button class="btn btn-sm btn-danger" @click="removeFavorite(item.id)">取消收藏</button>
        </div>
        <span class="meta">文档 #{{ item.doc_id }} · {{ item.created_at.slice(0, 16).replace('T', ' ') }}</span>
      </div>
      <div v-if="!favorites.length" class="empty">暂无收藏</div>
    </div>
  </div>
</template>

<style scoped>
.filters { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; align-items: center; }
.select.compact { width: 140px; }
.tabs { display: flex; gap: 6px; margin: 16px 0; }
.tabs button { border: 1px solid var(--border); background: #fff; border-radius: 8px; padding: 8px 14px; cursor: pointer; font-size: 13px; }
.tabs button.active { background: var(--primary); color: #fff; border-color: var(--primary); }
.hit { border-bottom: 1px solid #f1f5f9; padding: 14px 0; }
.hit strong { font-size: 13px; margin-right: 8px; }
.hit p { color: #475569; font-size: 12px; line-height: 1.7; margin: 10px 0 0; }
.score { color: var(--primary); font-size: 12px; }
.meta { color: var(--muted); font-size: 11px; }
</style>

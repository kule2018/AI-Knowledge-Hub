<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { collabApi } from '../api'

const route = useRoute()
const data = ref<{ question: string; answer: string; sources: any[]; views: number } | null>(null)
const error = ref('')

onMounted(async () => {
  try {
    data.value = await collabApi.getShare(route.params.token as string) as {
      question: string; answer: string; sources: any[]; views: number
    }
  } catch (e: any) {
    error.value = e.message || '分享不存在或已过期'
  }
})
</script>

<template>
  <div class="share-page">
    <div class="card">
      <div class="brand">Knowledge Hub · 分享的问答</div>
      <template v-if="data">
        <h1>{{ data.question }}</h1>
        <div class="answer">{{ data.answer }}</div>
        <div v-if="data.sources?.length" class="sources">
          <strong>参考来源</strong>
          <div v-for="(s, i) in data.sources" :key="i" class="source">{{ s.doc_name }}<span v-if="s.page_no"> 第 {{ s.page_no }} 页</span></div>
        </div>
        <div class="meta">浏览量 {{ data.views }}</div>
      </template>
      <div v-else class="empty">{{ error || '加载中…' }}</div>
    </div>
  </div>
</template>

<style scoped>
.share-page { max-width: 760px; margin: 40px auto; padding: 0 16px; }
.card { padding: 28px; }
.brand { color: var(--muted); font-size: 12px; margin-bottom: 18px; }
h1 { font-size: 20px; margin: 0 0 16px; }
.answer { white-space: pre-wrap; line-height: 1.8; font-size: 14px; }
.sources { margin-top: 20px; border-top: 1px solid var(--border); padding-top: 14px; font-size: 12px; }
.source { margin-top: 6px; color: var(--muted); }
.meta { margin-top: 16px; color: var(--muted); font-size: 11px; }
</style>

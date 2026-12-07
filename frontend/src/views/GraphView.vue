<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { graphApi } from '../api'
import type { GraphEdge, GraphNode } from '../types'

const nodes = ref<GraphNode[]>([])
const edges = ref<GraphEdge[]>([])
const stats = ref<Record<string, number>>({})
const keyword = ref('')
const viewNodes = computed(() => nodes.value.slice(0, 20))
const nodeIds = computed(() => new Set(viewNodes.value.map((n) => n.id)))
const viewEdges = computed(() =>
  edges.value.filter((e) => nodeIds.value.has(e.source_id) && nodeIds.value.has(e.target_id)).slice(0, 70)
)

const positions = computed<Record<number, { x: number; y: number }>>(() => {
  const result: Record<number, { x: number; y: number }> = {}
  viewNodes.value.forEach((node, index) => {
    const angle = (index / Math.max(viewNodes.value.length, 1)) * Math.PI * 2
    result[node.id] = {
      x: 360 + Math.cos(angle) * 250,
      y: 200 + Math.sin(angle) * 150,
    }
  })
  return result
})

async function load() {
  const data = await graphApi.overview()
  nodes.value = data.nodes
  edges.value = data.edges
  stats.value = data.stats
}

onMounted(load)

async function search() {
  if (!keyword.value.trim()) {
    await load()
    return
  }
  const data = await graphApi.query(keyword.value.trim())
  nodes.value = data.nodes
  edges.value = data.edges
}
</script>

<template>
  <div>
    <PageHeader title="知识图谱" subtitle="实体关系抽取与跨文档关联分析" />
    <div class="grid grid-3">
      <div class="card stat"><div class="label">实体节点</div><div class="value">{{ stats.entity_count || 0 }}</div></div>
      <div class="card stat"><div class="label">关系边</div><div class="value">{{ stats.relation_count || 0 }}</div></div>
      <div class="card stat"><div class="label">关联文档</div><div class="value">{{ stats.document_count || 0 }}</div></div>
    </div>

    <div class="graph-grid">
      <div class="card section">
        <div class="row-between">
          <div>
            <div class="section-title">知识关系网络</div>
            <div class="section-sub">展示 Top 20 高频实体及共现关系</div>
          </div>
          <div class="row">
            <input v-model="keyword" class="input search" placeholder="搜索实体" @keyup.enter="search" />
            <button class="btn btn-primary" @click="search">查询</button>
          </div>
        </div>
        <svg class="graph" viewBox="0 0 720 400">
          <line
            v-for="edge in viewEdges"
            :key="edge.id"
            :x1="positions[edge.source_id]?.x"
            :y1="positions[edge.source_id]?.y"
            :x2="positions[edge.target_id]?.x"
            :y2="positions[edge.target_id]?.y"
            stroke="#cbd5e1"
            stroke-width="0.6"
            :opacity="Math.min(0.45, 0.08 + edge.weight * 0.02)"
          />
          <g v-for="node in viewNodes" :key="node.id" @click="keyword = node.name; search()">
            <circle
              :cx="positions[node.id]?.x"
              :cy="positions[node.id]?.y"
              :r="Math.min(22, 8 + Math.sqrt(node.mentions) * 2)"
              :fill="node.type === '技术' || node.type === '模型' ? '#3b82f6' : node.type === '概念' ? '#8b5cf6' : '#10b981'"
              opacity="0.85"
              class="clickable"
            />
            <text
              :x="positions[node.id]?.x"
              :y="(positions[node.id]?.y ?? 0) + 3"
              text-anchor="middle"
              font-size="9"
              fill="#fff"
            >{{ node.name.slice(0, 6) }}</text>
          </g>
        </svg>
      </div>

      <div class="card section">
        <div class="section-title">实体列表</div>
        <div class="section-sub">按提及次数排序，点击可查询邻域</div>
        <button v-for="node in nodes.slice(0, 40)" :key="node.id" class="entity" @click="keyword = node.name; search()">
          <span class="dot" :style="{ background: node.type === '技术' ? '#3b82f6' : '#8b5cf6' }"></span>
          <span class="entity-name">{{ node.name }}</span>
          <span class="tag tag-gray">{{ node.type }}</span>
          <span class="count">×{{ node.mentions }}</span>
        </button>
        <div v-if="!nodes.length" class="empty">暂无实体，上传文档后自动抽取</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.graph-grid { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(260px, 1fr); gap: 16px; margin-top: 16px; align-items: start; }
.graph-grid .section { margin-top: 0; }
.search { width: 180px; }
.graph { width: 100%; height: auto; background: #f8fafc; border-radius: 10px; margin-top: 12px; }
.entity { display: flex; align-items: center; gap: 8px; width: 100%; border: none; background: none; padding: 7px 4px; border-bottom: 1px solid #f1f5f9; cursor: pointer; text-align: left; }
.entity:hover { background: #f8fafc; }
.dot { width: 7px; height: 7px; border-radius: 50%; }
.entity-name { flex: 1; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.count { color: var(--muted); font-size: 11px; }
@media (max-width: 1000px) { .graph-grid { grid-template-columns: 1fr; } }
</style>

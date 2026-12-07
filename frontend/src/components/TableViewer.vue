<script setup lang="ts">
import { computed, ref } from 'vue'
import { multimodalApi } from '../api'
import type { TableData } from '../types'

const props = defineProps<{
  table: TableData
  maxRows?: number
}>()

const sortKey = ref<number | null>(null)
const sortAsc = ref(true)
const filterText = ref('')

const displayRows = computed(() => {
  let rows = [...(props.table.rows || [])]
  if (filterText.value.trim()) {
    const needle = filterText.value.trim().toLowerCase()
    rows = rows.filter((row) => row.some((cell) => String(cell ?? '').toLowerCase().includes(needle)))
  }
  if (sortKey.value !== null) {
    const key = sortKey.value
    rows.sort((a, b) => {
      const av = String(a[key] ?? '')
      const bv = String(b[key] ?? '')
      const an = Number(av)
      const bn = Number(bv)
      if (!Number.isNaN(an) && !Number.isNaN(bv) && av.trim() && bv.trim()) {
        return sortAsc.value ? an - bn : bn - an
      }
      return sortAsc.value ? av.localeCompare(bv) : bv.localeCompare(av)
    })
  }
  return rows.slice(0, props.maxRows || 50)
})

function sortBy(index: number) {
  if (sortKey.value === index) sortAsc.value = !sortAsc.value
  else { sortKey.value = index; sortAsc.value = true }
}
</script>

<template>
  <div class="table-viewer">
    <div class="toolbar">
      <strong>{{ table.name }}</strong>
      <span v-if="table.page_no" class="tag">第 {{ table.page_no }} 页</span>
      <span v-if="table.sheet_name" class="tag tag-gray">{{ table.sheet_name }}</span>
      <span class="spacer" />
      <input v-model="filterText" class="input compact" placeholder="筛选表格内容" />
      <button class="btn btn-sm" @click="multimodalApi.exportTable(table.id)">导出 CSV</button>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th v-for="(header, i) in table.headers" :key="i" class="clickable" @click="sortBy(i)">
              {{ header }} <span class="sort">{{ sortKey === i ? (sortAsc ? '▲' : '▼') : '↕' }}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in displayRows" :key="i">
            <td v-for="(cell, j) in table.headers" :key="j">{{ row[j] ?? '' }}</td>
          </tr>
          <tr v-if="!displayRows.length"><td :colspan="table.headers.length" class="empty">无匹配数据</td></tr>
        </tbody>
      </table>
    </div>
    <div class="meta">共 {{ table.rows?.length || 0 }} 行 · 显示 {{ displayRows.length }} 行 · 解析置信度 {{ (table.confidence * 100).toFixed(0) }}%</div>
  </div>
</template>

<style scoped>
.table-viewer { border: 1px solid var(--border); border-radius: 9px; padding: 12px; background: #fff; }
.toolbar { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.toolbar strong { font-size: 13px; }
.input.compact { max-width: 180px; padding: 6px 9px; font-size: 12px; }
.spacer { flex: 1; }
.table-wrap { overflow-x: auto; max-height: 320px; overflow-y: auto; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th { background: #f8fafc; position: sticky; top: 0; white-space: nowrap; }
th, td { padding: 7px 10px; border: 1px solid var(--border); text-align: left; }
td { white-space: nowrap; }
.sort { color: var(--muted); font-size: 10px; }
.meta { color: var(--muted); font-size: 11px; margin-top: 8px; }
</style>

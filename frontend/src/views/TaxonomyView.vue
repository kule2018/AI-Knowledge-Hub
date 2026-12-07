<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { knowledgeApi, taxonomyApi } from '../api'
import type { Category, DocItem, Tag } from '../types'

const categories = ref<Category[]>([])
const tags = ref<Tag[]>([])
const docs = ref<DocItem[]>([])
const categoryForm = ref('')
const tagForm = ref({ name: '', color: '#2f7cf6' })
const drafts = ref<Record<number, string>>({})
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  categories.value = await taxonomyApi.categories()
  tags.value = await taxonomyApi.tags()
  docs.value = (await knowledgeApi.documents()).items
  for (const doc of docs.value) {
    if (drafts.value[doc.id] === undefined) drafts.value[doc.id] = (doc.tags || []).join(', ')
  }
}

async function addCategory() {
  if (!categoryForm.value.trim()) return
  await taxonomyApi.createCategory({ name: categoryForm.value })
  categoryForm.value = ''
  await load()
  notify('分类已创建')
}

async function addTag() {
  if (!tagForm.value.name.trim()) return
  await taxonomyApi.createTag(tagForm.value)
  tagForm.value = { name: '', color: '#2f7cf6' }
  await load()
  notify('标签已创建')
}

async function saveDoc(doc: DocItem) {
  await taxonomyApi.updateDocMeta(doc.id, {
    tags: (drafts.value[doc.id] || '').split(/[,，]/).map((t) => t.trim()).filter(Boolean),
    category_id: doc.category_id || null,
  })
  await load()
  notify('文档标签已更新')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="标签与分类" subtitle="构建知识分类体系，为文档打标并支持检索过滤" />
    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">分类体系</div>
        <div class="section-sub">分类用于目录化组织知识</div>
        <div class="row">
          <input v-model="categoryForm" class="input" placeholder="新分类名称" @keyup.enter="addCategory" />
          <button class="btn btn-primary" @click="addCategory">新增</button>
        </div>
        <div class="chips-list">
          <span v-for="item in categories" :key="item.id" class="chip-line">
            <span class="tag">{{ item.name }}</span>
            <button class="btn btn-sm btn-danger" @click="taxonomyApi.deleteCategory(item.id).then(load)">删除</button>
          </span>
        </div>
      </div>
      <div class="card section">
        <div class="section-title">标签库</div>
        <div class="section-sub">标签可多选，用于跨分类检索</div>
        <div class="row">
          <input v-model="tagForm.name" class="input" placeholder="新标签名称" @keyup.enter="addTag" />
          <input v-model="tagForm.color" class="input color" type="color" />
          <button class="btn btn-primary" @click="addTag">新增</button>
        </div>
        <div class="chips-list">
          <span v-for="item in tags" :key="item.id" class="chip-line">
            <span class="tag" :style="{ color: item.color, borderColor: item.color }">{{ item.name }}</span>
            <button class="btn btn-sm btn-danger" @click="taxonomyApi.deleteTag(item.id).then(load)">删除</button>
          </span>
        </div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">文档打标</div>
      <div class="section-sub">用逗号分隔多个标签，保存后可在全局搜索中过滤</div>
      <table>
        <thead><tr><th>文档</th><th>分类</th><th>标签</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="doc in docs" :key="doc.id">
            <td>{{ doc.name }}</td>
            <td>
              <select v-model="doc.category_id" class="select compact">
                <option :value="null">未分类</option>
                <option v-for="category in categories" :key="category.id" :value="category.id">{{ category.name }}</option>
              </select>
            </td>
            <td><input v-model="drafts[doc.id]" class="input compact" placeholder="标签1, 标签2" /></td>
            <td><button class="btn btn-sm" @click="saveDoc(doc)">保存</button></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.input.color { width: 46px; padding: 2px; }
.chips-list { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.chip-line { display: inline-flex; align-items: center; gap: 4px; }
.select.compact, .input.compact { width: auto; min-width: 130px; padding: 5px 8px; font-size: 12px; }
</style>

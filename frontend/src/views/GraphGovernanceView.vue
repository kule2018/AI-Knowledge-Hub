<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { EntityMerge, EntitySchema, RelationReview } from '../types'

const schemas = ref<EntitySchema[]>([])
const merges = ref<EntityMerge[]>([])
const reviews = ref<RelationReview[]>([])
const toast = ref('')
const schemaForm = ref({ name: '', entity_type: 'concept', color: '#3b82f6', rules: '' })
const mergeForm = ref({ source_ids: '', target_id: 0 })
const reviewForm = ref({ edge_id: 0, decision: 'approved' })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const [s, m, r] = await Promise.all([
    enterpriseApi.entitySchemas(), enterpriseApi.entityMerges(), enterpriseApi.relationReviews(),
  ])
  schemas.value = s
  merges.value = m
  reviews.value = r
}

async function createSchema() {
  if (!schemaForm.value.name.trim()) return
  await enterpriseApi.createSchema({
    name: schemaForm.value.name,
    entity_type: schemaForm.value.entity_type,
    color: schemaForm.value.color,
    rules: schemaForm.value.rules.split(/[,，\n]/).map((x) => x.trim()).filter(Boolean),
  })
  schemaForm.value.name = ''
  await load()
  notify('实体 Schema 已创建')
}

async function createMerge() {
  const ids = mergeForm.value.source_ids.split(/[,，]/).map((x) => Number(x.trim())).filter(Boolean)
  if (!ids.length || !mergeForm.value.target_id) return
  await enterpriseApi.createMerge({ source_ids: ids, target_id: mergeForm.value.target_id })
  mergeForm.value = { source_ids: '', target_id: 0 }
  await load()
  notify('合并任务已创建')
}

async function applyMerge(id: number) {
  await enterpriseApi.applyMerge(id)
  await load()
  notify('实体合并已应用')
}

async function createReview() {
  if (!reviewForm.value.edge_id) return
  await enterpriseApi.createReview(reviewForm.value)
  reviewForm.value = { edge_id: 0, decision: 'approved' }
  await load()
  notify('关系审核已提交')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="知识图谱治理" subtitle="实体 Schema、同义实体合并与关系人工审核闭环" />

    <div class="grid grid-3">
      <div class="card section">
        <div class="section-title">实体 Schema</div>
        <div class="section-sub">定义本体类型与抽取规则</div>
        <div class="field"><label>名称</label><input v-model="schemaForm.name" class="input" placeholder="例如：产品" /></div>
        <div class="field"><label>类型</label>
          <select v-model="schemaForm.entity_type" class="select">
            <option value="concept">概念</option><option value="person">人物</option><option value="org">组织</option>
            <option value="product">产品</option><option value="location">地点</option>
          </select>
        </div>
        <div class="field"><label>颜色</label><input v-model="schemaForm.color" class="input" type="color" /></div>
        <div class="field"><label>抽取规则（逗号分隔）</label><input v-model="schemaForm.rules" class="input" placeholder="关键词1, 关键词2" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createSchema">创建</button>
      </div>

      <div class="card section">
        <div class="section-title">实体合并</div>
        <div class="section-sub">将同义实体归并到目标节点</div>
        <div class="field"><label>来源实体 ID（逗号分隔）</label><input v-model="mergeForm.source_ids" class="input" placeholder="12, 15" /></div>
        <div class="field"><label>目标实体 ID</label><input v-model.number="mergeForm.target_id" class="input" type="number" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createMerge">创建合并任务</button>
        <table style="margin-top:14px">
          <thead><tr><th>来源</th><th>目标</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="m in merges" :key="m.id">
              <td>{{ (m.source_ids || []).join(', ') }}</td><td>#{{ m.target_id }}</td>
              <td><span :class="m.status === 'applied' ? 'tag tag-green' : 'tag tag-amber'">{{ m.status }}</span></td>
              <td><button class="btn btn-sm" :disabled="m.status === 'applied'" @click="applyMerge(m.id)">应用</button></td>
            </tr>
            <tr v-if="!merges.length"><td colspan="4" class="empty">暂无合并任务</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card section">
        <div class="section-title">关系审核</div>
        <div class="section-sub">对抽取出的图谱关系进行人工校正</div>
        <div class="field"><label>边 ID</label><input v-model.number="reviewForm.edge_id" class="input" type="number" /></div>
        <div class="field"><label>审核结论</label>
          <select v-model="reviewForm.decision" class="select"><option value="approved">确认</option><option value="rejected">驳回</option></select>
        </div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createReview">提交审核</button>
        <table style="margin-top:14px">
          <thead><tr><th>边</th><th>结论</th></tr></thead>
          <tbody>
            <tr v-for="r in reviews" :key="r.id"><td>#{{ r.edge_id }}</td><td>{{ r.decision }}</td></tr>
            <tr v-if="!reviews.length"><td colspan="2" class="empty">暂无审核记录</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">Schema 列表</div>
      <table>
        <thead><tr><th>名称</th><th>类型</th><th>颜色</th><th>规则</th></tr></thead>
        <tbody>
          <tr v-for="s in schemas" :key="s.id">
            <td><span class="dot" :style="{ background: s.color }" /> {{ s.name }}</td>
            <td>{{ s.entity_type }}</td><td class="mono">{{ s.color }}</td>
            <td><span v-for="rule in s.rules" :key="rule" class="chip">{{ rule }}</span></td>
          </tr>
          <tr v-if="!schemas.length"><td colspan="4" class="empty">暂无实体 Schema</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }
</style>

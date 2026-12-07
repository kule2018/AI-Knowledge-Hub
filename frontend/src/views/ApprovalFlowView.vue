<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { ApprovalFlow, ApprovalInstance } from '../types'

const flows = ref<ApprovalFlow[]>([])
const approvals = ref<ApprovalInstance[]>([])
const toast = ref('')
const flowForm = ref({ name: '', steps: '[{"role":"admin"},{"role":"manager"}]', enabled: true })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  flows.value = await enterpriseApi.approvalFlows()
  approvals.value = await enterpriseApi.approvals()
}

async function createFlow() {
  if (!flowForm.value.name.trim()) return
  let steps: Array<Record<string, any>> = []
  try { steps = JSON.parse(flowForm.value.steps) } catch { notify('步骤 JSON 格式错误'); return }
  await enterpriseApi.createFlow({ name: flowForm.value.name, steps, enabled: flowForm.value.enabled })
  flowForm.value.name = ''
  await load()
  notify('审批流已创建')
}

async function decide(id: number, decision: string) {
  await enterpriseApi.approvalDecision(id, decision)
  await load()
  notify(decision === 'approved' ? '已通过审批' : '已驳回')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="多级审批流" subtitle="按角色/部门路由、顺序审批与超时升级" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">创建审批流</div>
        <div class="section-sub">steps 为有序角色数组，审批逐级流转</div>
        <div class="field"><label>流程名称</label><input v-model="flowForm.name" class="input" placeholder="例如：合同文档三级审批" /></div>
        <div class="field"><label>审批步骤（JSON）</label><textarea v-model="flowForm.steps" class="textarea" rows="4" /></div>
        <label class="check"><input v-model="flowForm.enabled" type="checkbox" /> 启用此流程</label>
        <button class="btn btn-primary" style="margin-top:14px" @click="createFlow">创建流程</button>
      </div>

      <div class="card section">
        <div class="section-title">流程定义</div>
        <table>
          <thead><tr><th>名称</th><th>步骤</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="flow in flows" :key="flow.id">
              <td>{{ flow.name }}</td>
              <td>
                <span v-for="(step, i) in flow.steps" :key="i" class="chip">步骤 {{ i + 1 }}: {{ step.role || step.department || '指定人' }}</span>
              </td>
              <td><span :class="flow.enabled ? 'tag tag-green' : 'tag tag-gray'">{{ flow.enabled ? '启用' : '停用' }}</span></td>
            </tr>
            <tr v-if="!flows.length"><td colspan="3" class="empty">暂无审批流</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">待处理审批</div>
      <div class="section-sub">审批通过后自动将关联文档标记为已发布</div>
      <table>
        <thead><tr><th>实例 ID</th><th>文档</th><th>流程</th><th>当前步骤</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="inst in approvals" :key="inst.id">
            <td>#{{ inst.id }}</td><td>文档 #{{ inst.doc_id }}</td><td>流程 #{{ inst.flow_id }}</td>
            <td>第 {{ inst.current_step + 1 }} 级</td>
            <td><span :class="inst.status === 'approved' ? 'tag tag-green' : inst.status === 'rejected' ? 'tag tag-red' : 'tag tag-amber'">{{ inst.status }}</span></td>
            <td v-if="inst.status === 'pending'">
              <button class="btn btn-sm btn-primary" @click="decide(inst.id, 'approved')">通过</button>
              <button class="btn btn-sm btn-danger" @click="decide(inst.id, 'rejected')">驳回</button>
            </td>
            <td v-else>-</td>
          </tr>
          <tr v-if="!approvals.length"><td colspan="6" class="empty">暂无审批实例</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.check { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
</style>

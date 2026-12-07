<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { Invitation, Workspace, WorkspaceMember } from '../types'

const workspaces = ref<Workspace[]>([])
const members = ref<WorkspaceMember[]>([])
const invitations = ref<Invitation[]>([])
const quota = ref<Record<string, number>>({})
const activeId = ref(0)
const toast = ref('')

const wsForm = ref({ name: '', slug: '', plan: 'team', quota_docs: 1000, quota_users: 50 })
const inviteForm = ref({ email: '', role: 'member' })
const memberForm = ref({ email: '', role: 'member' })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  workspaces.value = await enterpriseApi.workspaces()
  activeId.value = workspaces.value.find((w) => w.current)?.id || workspaces.value[0]?.id || 0
  if (activeId.value) {
    await Promise.all([
      loadMembers(),
      enterpriseApi.quota(activeId.value).then((q) => (quota.value = q)),
    ])
  }
  invitations.value = await enterpriseApi.invitations()
}

async function loadMembers() {
  if (activeId.value) members.value = await enterpriseApi.members(activeId.value)
}

async function switchWs(id: number) {
  await enterpriseApi.switchWorkspace(id)
  notify('工作空间已切换，刷新后全局数据隔离生效')
  await load()
}

async function createWs() {
  if (!wsForm.value.name.trim() || !wsForm.value.slug.trim()) return
  await enterpriseApi.createWorkspace(wsForm.value)
  wsForm.value = { name: '', slug: '', plan: 'team', quota_docs: 1000, quota_users: 50 }
  await load()
  notify('工作空间已创建')
}

async function addMember() {
  if (!memberForm.value.email.trim()) return
  await enterpriseApi.addMember(activeId.value, memberForm.value)
  memberForm.value = { email: '', role: 'member' }
  await loadMembers()
  notify('成员已添加')
}

async function removeMember(userId: number) {
  await enterpriseApi.removeMember(activeId.value, userId)
  await loadMembers()
  notify('成员已移除')
}

async function invite() {
  if (!inviteForm.value.email.trim()) return
  const result = await enterpriseApi.invite(inviteForm.value)
  inviteForm.value = { email: '', role: 'member' }
  await load()
  notify(`邀请已创建，令牌：${result.token.slice(0, 16)}…`)
}

async function copyToken(token: string) {
  await navigator.clipboard.writeText(token)
  notify('邀请令牌已复制')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="多租户工作空间" subtitle="租户隔离、成员邀请、空间切换与套餐配额" />

    <div class="grid grid-3">
      <div v-for="ws in workspaces" :key="ws.id" class="card stat" :class="{ current: ws.current }">
        <div class="row-between">
          <span class="label">{{ ws.name }}</span>
          <span class="tag" :class="ws.current ? 'tag-green' : 'tag-gray'">{{ ws.current ? '当前空间' : ws.plan }}</span>
        </div>
        <div class="value">{{ ws.slug }}</div>
        <div class="hint">文档配额 {{ ws.quota_docs }} · 成员配额 {{ ws.quota_users }}</div>
        <div class="row" style="margin-top:12px">
          <button v-if="!ws.current" class="btn btn-sm btn-primary" @click="switchWs(ws.id)">切换</button>
          <span v-else class="tag tag-green">使用中</span>
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">新建工作空间</div>
        <div class="section-sub">每个空间拥有独立的知识库、成员与配额</div>
        <div class="field"><label>名称</label><input v-model="wsForm.name" class="input" placeholder="例如：华东销售中心" /></div>
        <div class="field"><label>标识（slug）</label><input v-model="wsForm.slug" class="input" placeholder="例如：east-sales" /></div>
        <div class="field"><label>套餐</label>
          <select v-model="wsForm.plan" class="select">
            <option value="team">团队版</option><option value="enterprise">企业版</option><option value="trial">试用版</option>
          </select>
        </div>
        <div class="row" style="margin-top:14px">
          <div class="field" style="flex:1"><label>文档配额</label><input v-model.number="wsForm.quota_docs" class="input" type="number" /></div>
          <div class="field" style="flex:1"><label>成员配额</label><input v-model.number="wsForm.quota_users" class="input" type="number" /></div>
        </div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createWs">创建</button>
      </div>

      <div class="card section">
        <div class="section-title">配额使用情况</div>
        <div class="section-sub">工作空间 {{ activeId }} 的资源消耗</div>
        <div class="quota-item"><span>文档</span><strong>{{ quota.docs || 0 }} / {{ quota.quota_docs || '-' }}</strong></div>
        <div class="quota-item"><span>知识库</span><strong>{{ quota.bases || 0 }}</strong></div>
        <div class="quota-item"><span>成员</span><strong>{{ quota.members || 0 }} / {{ quota.quota_users || '-' }}</strong></div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">成员管理</div>
      <div class="section-sub">按角色控制工作空间内的权限</div>
      <div class="row">
        <input v-model="memberForm.email" class="input" style="flex:2" placeholder="已注册用户邮箱" />
        <select v-model="memberForm.role" class="select" style="flex:0 0 130px">
          <option value="admin">管理员</option><option value="manager">知识管理员</option><option value="member">成员</option>
        </select>
        <button class="btn btn-primary" @click="addMember">添加成员</button>
      </div>
      <table style="margin-top:16px">
        <thead><tr><th>用户</th><th>邮箱</th><th>角色</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="m in members" :key="m.id">
            <td>#{{ m.user_id }}</td><td>{{ m.email }}</td>
            <td><span class="tag">{{ m.role }}</span></td>
            <td><span :class="m.status === 'active' ? 'tag tag-green' : 'tag tag-gray'">{{ m.status }}</span></td>
            <td><button class="btn btn-sm btn-danger" @click="removeMember(m.user_id)">移除</button></td>
          </tr>
          <tr v-if="!members.length"><td colspan="5" class="empty">暂无成员</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="section-title">邮件邀请</div>
      <div class="section-sub">生成邀请令牌，供新用户加入工作空间</div>
      <div class="row">
        <input v-model="inviteForm.email" class="input" style="flex:2" placeholder="被邀请人邮箱" />
        <select v-model="inviteForm.role" class="select" style="flex:0 0 130px">
          <option value="member">成员</option><option value="manager">知识管理员</option><option value="admin">管理员</option>
        </select>
        <button class="btn btn-primary" @click="invite">发送邀请</button>
      </div>
      <table style="margin-top:16px">
        <thead><tr><th>邮箱</th><th>角色</th><th>令牌</th><th>过期时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="inv in invitations" :key="inv.id">
            <td>{{ inv.email }}</td><td>{{ inv.role }}</td>
            <td class="mono" style="font-size:11px">{{ inv.token.slice(0, 20) }}…</td>
            <td>{{ inv.expires_at?.slice(0, 10) || '-' }}</td>
            <td><button class="btn btn-sm" @click="copyToken(inv.token)">复制令牌</button></td>
          </tr>
          <tr v-if="!invitations.length"><td colspan="5" class="empty">暂无邀请</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.current { border-color: var(--primary); box-shadow: 0 0 0 2px rgba(47,124,246,.12); }
.quota-item { display: flex; justify-content: space-between; padding: 12px 0; border-bottom: 1px solid #f1f5f9; }
.quota-item:last-child { border-bottom: none; }
.quota-item span { color: var(--muted); font-size: 13px; }
</style>

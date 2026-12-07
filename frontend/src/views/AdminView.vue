<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { adminApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type { AdminUser, Department } from '../types'

const departments = ref<Department[]>([])
const users = ref<AdminUser[]>([])
const deptForm = ref({ name: '', description: '' })
const aclDrafts = ref<Record<number, string>>({})
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  departments.value = await adminApi.departments()
  users.value = await adminApi.users()
  await knowledge.loadBases()
  for (const base of knowledge.bases) {
    if (aclDrafts.value[base.id] === undefined) {
      aclDrafts.value[base.id] = (base.acl || []).join(', ')
    }
  }
}

const knowledge = useKnowledgeStore()

async function createDepartment() {
  if (!deptForm.value.name.trim()) return
  await adminApi.createDepartment(deptForm.value)
  deptForm.value = { name: '', description: '' }
  await load()
  notify('部门已创建')
}

async function updateUser(user: AdminUser, field: 'role' | 'department_id' | 'is_active', value: any) {
  await adminApi.updateUser(user.id, { [field]: value })
  await load()
  notify('用户信息已更新')
}

async function saveAcl(baseId: number) {
  const acl = (aclDrafts.value[baseId] || '')
    .split(/[,，]/)
    .map((item) => item.trim())
    .filter(Boolean)
  await adminApi.updateAcl(baseId, acl)
  await knowledge.loadBases()
  notify('ACL 已保存')
}

function deptName(id: number | null) {
  return departments.value.find((d) => d.id === id)?.name || '-'
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="用户与权限" subtitle="部门管理、角色分配与知识库 ACL 配置" />

    <div class="card section">
      <div class="section-title">部门管理</div>
      <div class="section-sub">ACL 中可填写部门名称，按部门批量授权</div>
      <div class="row">
        <input v-model="deptForm.name" class="input name" placeholder="部门名称" />
        <input v-model="deptForm.description" class="input" placeholder="部门描述" />
        <button class="btn btn-primary" @click="createDepartment">新建部门</button>
      </div>
      <div class="dept-grid">
        <div v-for="dept in departments" :key="dept.id" class="dept">
          <strong>{{ dept.name }}</strong>
          <span>{{ dept.description || '暂无描述' }}</span>
        </div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">用户管理</div>
      <div class="section-sub">角色决定可执行操作，部门与邮箱参与 ACL 判定</div>
      <table>
        <thead><tr><th>用户</th><th>邮箱</th><th>角色</th><th>部门</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="user in users" :key="user.id">
            <td>{{ user.display_name || '-' }}</td>
            <td>{{ user.email }}</td>
            <td>
              <select class="select compact" :value="user.role" @change="updateUser(user, 'role', ($event.target as HTMLSelectElement).value)">
                <option value="admin">管理员</option>
                <option value="manager">知识管理员</option>
                <option value="member">成员</option>
                <option value="guest">访客</option>
              </select>
            </td>
            <td>
              <select class="select compact" :value="user.department_id ?? ''" @change="updateUser(user, 'department_id', Number(($event.target as HTMLSelectElement).value) || null)">
                <option value="">未分配</option>
                <option v-for="dept in departments" :key="dept.id" :value="dept.id">{{ dept.name }}</option>
              </select>
            </td>
            <td>
              <button class="tag" :class="user.is_active ? 'tag-green' : 'tag-red'" @click="updateUser(user, 'is_active', !user.is_active)">
                {{ user.is_active ? '启用' : '禁用' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="section-title">知识库 ACL</div>
      <div class="section-sub">留空表示所有人可见；可填写邮箱、角色（admin/member）或部门名称，用逗号分隔</div>
      <div v-for="base in knowledge.bases" :key="base.id" class="acl-row">
        <div class="acl-name">{{ base.name }}</div>
        <input v-model="aclDrafts[base.id]" class="input" placeholder="例如：demo@knowledge-hub.com, 产品部, admin" />
        <button class="btn btn-sm" @click="saveAcl(base.id)">保存</button>
      </div>
      <div v-if="!knowledge.bases.length" class="empty">暂无知识库</div>
    </div>
  </div>
</template>

<style scoped>
.input.name { width: 180px; }
.dept-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 14px; }
.dept { border: 1px solid var(--border); border-radius: 8px; padding: 12px; display: flex; flex-direction: column; gap: 6px; }
.dept span { color: var(--muted); font-size: 11px; }
.select.compact { width: auto; padding: 5px 8px; font-size: 12px; }
.acl-row { display: grid; grid-template-columns: 160px 1fr auto; gap: 10px; align-items: center; padding: 8px 0; border-bottom: 1px solid #f1f5f9; }
.acl-name { font-size: 12px; font-weight: 600; }
button.tag { border: none; cursor: pointer; }
@media (max-width: 900px) { .dept-grid { grid-template-columns: repeat(2, 1fr); } .acl-row { grid-template-columns: 1fr; } }
</style>

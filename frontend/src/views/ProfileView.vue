<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { profileApi } from '../api'
import { useAuthStore } from '../stores/auth'
import type { Profile } from '../types'

const auth = useAuthStore()
const profile = ref<Profile | null>(null)
const form = ref({ display_name: '', email: '' })
const password = ref({ old_password: '', new_password: '' })
const preferences = ref<Record<string, boolean>>({
  email_notify: true,
  desktop_notify: true,
  compact_mode: false,
})
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  profile.value = await profileApi.get()
  form.value = {
    display_name: profile.value.display_name || '',
    email: profile.value.email,
  }
  preferences.value = { ...preferences.value, ...(profile.value.preferences || {}) }
}

async function saveProfile() {
  await profileApi.update(form.value)
  await auth.fetchMe()
  await load()
  notify('个人资料已更新')
}

async function savePassword() {
  if (!password.value.old_password || !password.value.new_password) return
  await profileApi.password(password.value.old_password, password.value.new_password)
  password.value = { old_password: '', new_password: '' }
  notify('密码已修改')
}

async function savePreferences() {
  await profileApi.preferences(preferences.value)
  await load()
  notify('偏好设置已保存')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="个人中心" subtitle="管理个人资料、密码与通知偏好" />
    <div class="grid grid-2">
      <div class="card section">
        <div class="row">
          <div class="avatar">{{ (form.display_name || 'U').slice(0, 1).toUpperCase() }}</div>
          <div>
            <div class="section-title">{{ form.display_name || '用户' }}</div>
            <div class="section-sub">{{ profile?.role }} · 部门 #{{ profile?.department_id || '-' }}</div>
          </div>
        </div>
        <div class="field" style="margin-top: 18px"><label>显示名称</label><input v-model="form.display_name" class="input" /></div>
        <div class="field"><label>邮箱</label><input v-model="form.email" class="input" type="email" /></div>
        <button class="btn btn-primary" style="margin-top: 14px" @click="saveProfile">保存资料</button>
      </div>

      <div class="card section">
        <div class="section-title">修改密码</div>
        <div class="section-sub">新密码至少 10 位，修改后需重新登录</div>
        <div class="field"><label>原密码</label><input v-model="password.old_password" class="input" type="password" /></div>
        <div class="field"><label>新密码</label><input v-model="password.new_password" class="input" type="password" minlength="10" /></div>
        <button class="btn btn-primary" style="margin-top: 14px" @click="savePassword">修改密码</button>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">偏好设置</div>
      <div class="section-sub">控制通知方式与界面行为</div>
      <div class="prefs">
        <label><input v-model="preferences.email_notify" type="checkbox" /> 邮件通知</label>
        <label><input v-model="preferences.desktop_notify" type="checkbox" /> 站内消息通知</label>
        <label><input v-model="preferences.compact_mode" type="checkbox" /> 紧凑列表模式</label>
      </div>
      <button class="btn btn-primary" style="margin-top: 14px" @click="savePreferences">保存偏好</button>
    </div>
  </div>
</template>

<style scoped>
.avatar { width: 48px; height: 48px; border-radius: 12px; background: #eff6ff; color: var(--primary); display: grid; place-items: center; font-size: 20px; font-weight: 700; margin-right: 14px; }
.prefs { display: flex; gap: 24px; flex-wrap: wrap; }
.prefs label { font-size: 13px; display: flex; align-items: center; gap: 6px; }
</style>

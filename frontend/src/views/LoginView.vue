<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const email = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(email.value, password.value)
    router.push('/knowledge')
  } catch (e: any) {
    error.value = e.message || '登录失败'
  } finally {
    loading.value = false
  }
}

function fillDemo() {
  email.value = 'demo@knowledge-hub.com'
  password.value = 'Knowledge2026'
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card">
      <div class="left">
        <div class="brand"><span class="logo">✦</span><div><strong>Knowledge Hub</strong><small>企业级 AI 知识中台</small></div></div>
        <h1>让企业知识<br />随问随答</h1>
        <p>开箱即用的企业级 RAG 平台，覆盖文档解析、混合检索、精排与智能问答。</p>
        <ul>
          <li>Hybrid Search · BM25 + 向量检索</li>
          <li>Weighted RRF · Reranker 精排</li>
          <li>JWT / RBAC / ACL 文档级权限</li>
          <li>Parent-Child 上下文回填</li>
        </ul>
        <div class="version">V2.0 · Enterprise RAG Platform</div>
      </div>
      <div class="right">
        <h2>登录控制台</h2>
        <p class="sub">使用企业邮箱登录知识中台</p>
        <form @submit.prevent="submit">
          <div class="field">
            <label>企业邮箱</label>
            <input v-model="email" class="input" type="email" placeholder="企业邮箱" required />
          </div>
          <div class="field">
            <label>密码</label>
            <input v-model="password" class="input" type="password" placeholder="密码（至少 10 位）" required />
          </div>
          <p v-if="error" class="error-text">{{ error }}</p>
          <button class="btn btn-primary submit" :disabled="loading">登录</button>
        </form>
        <div class="switch">切换到注册 <router-link to="/register">注册 →</router-link></div>
        <div class="demo">
          <div><strong>演示账号</strong><span>demo@knowledge-hub.com / Knowledge2026</span></div>
          <button class="btn btn-sm" @click="fillDemo">一键填入</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.auth-page { min-height: 100vh; display: grid; place-items: center; background: radial-gradient(circle at 25% 15%, #1e3a8a 0%, #0b1220 55%, #070b14 100%); padding: 24px; }
.auth-card { width: 860px; max-width: 100%; min-height: 480px; display: grid; grid-template-columns: 1fr 1fr; background: #fff; border-radius: 16px; overflow: hidden; box-shadow: 0 30px 80px rgba(0,0,0,.35); }
.left { background: linear-gradient(155deg, #1d4ed8, #0f172a 65%); color: #fff; padding: 44px 38px; display: flex; flex-direction: column; }
.brand { display: flex; align-items: center; gap: 10px; margin-bottom: 42px; }
.brand .logo { width: 34px; height: 34px; border-radius: 9px; background: rgba(255,255,255,.15); display: grid; place-items: center; font-size: 18px; }
.brand strong { display: block; font-size: 14px; }
.brand small { color: #a9bdf0; font-size: 10px; }
.left h1 { font-size: 32px; line-height: 1.3; margin: 0 0 14px; }
.left p { color: #b6c6e8; font-size: 13px; line-height: 1.7; margin: 0 0 24px; }
.left ul { list-style: none; padding: 0; margin: 0; font-size: 12px; color: #dbe6ff; line-height: 2.1; }
.left ul li::before { content: '•'; color: #60a5fa; margin-right: 8px; }
.version { margin-top: auto; color: #7f97c8; font-size: 10px; }
.right { padding: 46px 42px; }
.right h2 { margin: 0 0 6px; font-size: 20px; }
.sub { color: var(--muted); font-size: 12px; margin: 0 0 24px; }
form { display: flex; flex-direction: column; gap: 16px; }
.submit { width: 100%; padding: 11px; margin-top: 4px; }
.switch { text-align: center; color: var(--muted); font-size: 12px; margin-top: 16px; }
.switch a { color: var(--primary); }
.demo { margin-top: 24px; background: #eff6ff; border: 1px solid #dbeafe; border-radius: 9px; padding: 12px 14px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.demo strong { display: block; font-size: 12px; }
.demo span { color: #64748b; font-size: 11px; }
@media (max-width: 760px) { .auth-card { grid-template-columns: 1fr; } .left { display: none; } }
</style>

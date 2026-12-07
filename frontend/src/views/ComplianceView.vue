<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { DlpRule } from '../types'

const sso = ref<Record<string, any>>({ provider: 'oidc', enabled: false, jit_provisioning: true })
const rules = ref<DlpRule[]>([])
const toast = ref('')
const checkText = ref('客户身份证号 110101199001011234，电话 13800138000')
const checkResult = ref<{ masked: string; blocked: boolean } | null>(null)
const dlpForm = ref({ name: '', pattern: '', action: 'mask', enabled: true })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  sso.value = { ...sso.value, ...(await enterpriseApi.sso()) }
  rules.value = await enterpriseApi.dlpRules()
}

async function saveSso() {
  await enterpriseApi.saveSso(sso.value)
  notify('SSO 配置已保存')
}

async function getSsoUrl() {
  const result = await enterpriseApi.ssoUrl(`${window.location.origin}/login`)
  await navigator.clipboard.writeText(result.url)
  notify('授权地址已复制')
}

async function createRule() {
  if (!dlpForm.value.name.trim() || !dlpForm.value.pattern.trim()) return
  await enterpriseApi.createDlp(dlpForm.value)
  dlpForm.value = { name: '', pattern: '', action: 'mask', enabled: true }
  await load()
  notify('DLP 规则已创建')
}

async function removeRule(id: number) {
  await enterpriseApi.deleteDlp(id)
  await load()
  notify('规则已删除')
}

async function check() {
  checkResult.value = await enterpriseApi.checkDlp(checkText.value)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="企业身份与合规" subtitle="SSO 单点登录、SCIM 用户同步与敏感内容防护" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">SSO 配置</div>
        <div class="section-sub">支持 OIDC / OAuth 2.0、SAML 与 LDAP，启用 JIT 自动开户</div>
        <div class="field"><label>协议</label>
          <select v-model="sso.provider" class="select">
            <option value="oidc">OIDC / OAuth 2.0</option><option value="saml">SAML 2.0</option><option value="ldap">LDAP</option>
          </select>
        </div>
        <div class="field"><label>Client ID</label><input v-model="sso.client_id" class="input" placeholder="应用标识" /></div>
        <div class="field"><label>Client Secret</label><input v-model="sso.client_secret" class="input" type="password" placeholder="密钥" /></div>
        <div class="field"><label>Issuer / 元数据地址</label><input v-model="sso.issuer" class="input" placeholder="https://idp.example.com" /></div>
        <div class="field"><label>LDAP 地址（如使用 LDAP）</label><input v-model="sso.ldap_url" class="input" placeholder="ldap://localhost:389" /></div>
        <div class="row" style="margin-top:12px">
          <label class="check"><input v-model="sso.jit_provisioning" type="checkbox" /> 启用 JIT 自动开户</label>
          <label class="check"><input v-model="sso.enabled" type="checkbox" /> 启用 SSO</label>
        </div>
        <div class="row" style="margin-top:14px">
          <button class="btn btn-primary" @click="saveSso">保存配置</button>
          <button class="btn" :disabled="!sso.enabled" @click="getSsoUrl">复制授权地址</button>
        </div>
      </div>

      <div class="card section">
        <div class="section-title">SCIM 用户同步</div>
        <div class="section-sub">通过标准 SCIM 2.0 接口与 IdP 双向同步用户生命周期</div>
        <pre class="code">GET    /api/v1/identity/scim/Users
POST   /api/v1/identity/scim/Users
PATCH  /api/v1/identity/scim/Users/{id}

示例请求体：
{
  "userName": "zhangsan@example.com",
  "displayName": "张三",
  "active": true
}</pre>
        <div class="section-title" style="margin-top:18px">SSO 回调</div>
        <div class="section-sub">POST /api/v1/identity/sso/callback?code=…&amp;email=…</div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">敏感内容规则（DLP）</div>
        <div class="section-sub">命中正则后按动作脱敏或拦截</div>
        <div class="field"><label>规则名称</label><input v-model="dlpForm.name" class="input" placeholder="例如：身份证号" /></div>
        <div class="field"><label>正则表达式</label><input v-model="dlpForm.pattern" class="input" placeholder="\d{17}[\dXx]" /></div>
        <div class="field"><label>动作</label>
          <select v-model="dlpForm.action" class="select"><option value="mask">脱敏</option><option value="block">拦截</option></select>
        </div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createRule">新建规则</button>
        <table style="margin-top:16px">
          <thead><tr><th>名称</th><th>模式</th><th>动作</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="rule in rules" :key="rule.id">
              <td>{{ rule.name }}</td><td class="mono" style="font-size:11px">{{ rule.pattern }}</td>
              <td><span :class="rule.action === 'block' ? 'tag tag-red' : 'tag tag-amber'">{{ rule.action }}</span></td>
              <td><button class="btn btn-sm btn-danger" @click="removeRule(rule.id)">删除</button></td>
            </tr>
            <tr v-if="!rules.length"><td colspan="4" class="empty">暂无 DLP 规则</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card section">
        <div class="section-title">合规检查器</div>
        <div class="section-sub">输入文本验证脱敏与拦截效果</div>
        <div class="field"><label>待检查文本</label><textarea v-model="checkText" class="textarea" rows="4" /></div>
        <button class="btn btn-primary" style="margin-top:12px" @click="check">执行检查</button>
        <div v-if="checkResult" class="result">
          <div class="section-title" style="margin-bottom:8px">检查结果</div>
          <p><strong>是否拦截：</strong>
            <span :class="checkResult.blocked ? 'tag tag-red' : 'tag tag-green'">{{ checkResult.blocked ? '是' : '否' }}</span>
          </p>
          <p><strong>脱敏后：</strong></p>
          <pre class="masked">{{ checkResult.masked }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.check { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
.code, .masked { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 14px; white-space: pre-wrap; font-size: 12px; line-height: 1.7; }
.masked { background: #f8fafc; color: var(--text); border: 1px solid var(--border); }
.result { margin-top: 16px; padding: 14px; background: #f8fafc; border-radius: 8px; }
.result p { margin: 6px 0; font-size: 13px; }
</style>

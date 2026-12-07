<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { productionApi, growthApi } from '../api'
import { useKnowledgeStore } from '../stores/knowledge'
import type {
  AlertEvent, AlertRule, ContentScan, FeatureFlag, Invoice, Order,
  SecretInfo, Subscription, UserGroup,
} from '../types'

const knowledge = useKnowledgeStore()
const secrets = ref<SecretInfo[]>([])
const scans = ref<ContentScan[]>([])
const groups = ref<UserGroup[]>([])
const subscription = ref<Subscription | null>(null)
const orders = ref<Order[]>([])
const invoices = ref<Invoice[]>([])
const rules = ref<AlertRule[]>([])
const events = ref<AlertEvent[]>([])
const cache = ref({ entries: 0, hits: 0, active: 0 })
const flags = ref<FeatureFlag[]>([])
const toast = ref('')

const secretForm = ref({ name: '', value: '' })
const groupForm = ref({ name: '', description: '', user_ids: '' })
const ruleForm = ref({ name: '', metric: 'query_errors', operator: '>', threshold: 10, window_minutes: 5 })
const flagForm = ref({ key: '', rollout_percentage: 0 })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const [s, c, g, sub, o, i, r, e, ca, f] = await Promise.all([
    productionApi.secrets(), productionApi.contentScans(), productionApi.userGroups(),
    productionApi.subscription(), productionApi.orders(), productionApi.invoices(),
    productionApi.alertRules(), productionApi.alertEvents(), productionApi.cacheStats(),
    productionApi.featureFlags(),
  ])
  secrets.value = s; scans.value = c; groups.value = g; subscription.value = sub
  orders.value = o; invoices.value = i; rules.value = r; events.value = e
  cache.value = ca; flags.value = f
}

async function saveSecret() {
  if (!secretForm.value.name || !secretForm.value.value) return
  await productionApi.saveSecret(secretForm.value.name, secretForm.value.value)
  secretForm.value = { name: '', value: '' }
  await load()
  notify('密钥已加密保存')
}

async function createGroup() {
  if (!groupForm.value.name.trim()) return
  await productionApi.createUserGroup({
    name: groupForm.value.name,
    description: groupForm.value.description,
    user_ids: groupForm.value.user_ids.split(/[,，]/).map((x) => Number(x.trim())).filter(Boolean),
  })
  groupForm.value = { name: '', description: '', user_ids: '' }
  await load()
  notify('用户组已创建')
}

async function checkout(plan: string) {
  await productionApi.checkout(plan)
  await load()
  notify(`已切换到 ${plan} 套餐`)
}

async function createRule() {
  if (!ruleForm.value.name.trim()) return
  await productionApi.createAlertRule(ruleForm.value)
  ruleForm.value.name = ''
  await load()
  notify('告警规则已创建')
}

async function evaluate() {
  const result = await productionApi.evaluateAlerts()
  await load()
  notify(`本次触发 ${result.fired} 条告警`)
}

async function clearCache() {
  await productionApi.clearCache()
  await load()
  notify('缓存已清理')
}

async function createFlag() {
  if (!flagForm.value.key.trim()) return
  await productionApi.createFeatureFlag(flagForm.value)
  flagForm.value = { key: '', rollout_percentage: 0 }
  await load()
  notify('功能开关已创建')
}

async function toggleFlag(flag: FeatureFlag) {
  await productionApi.updateFeatureFlag(flag.id, { enabled: !flag.enabled })
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="生产化控制台" subtitle="认证安全、密钥、内容审核、计费、告警、缓存与灰度" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">密钥管理</div>
        <div class="section-sub">密钥加密存储，列表不展示明文</div>
        <div class="row">
          <input v-model="secretForm.name" class="input" placeholder="密钥名称，如 LLM_API_KEY" />
          <input v-model="secretForm.value" class="input" type="password" placeholder="密钥值" />
          <button class="btn btn-primary" @click="saveSecret">保存</button>
        </div>
        <table style="margin-top:14px">
          <thead><tr><th>名称</th><th>来源</th><th>值</th><th>更新时间</th></tr></thead>
          <tbody>
            <tr v-for="s in secrets" :key="s.id"><td>{{ s.name }}</td><td>{{ s.provider }}</td><td class="mono">{{ s.masked }}</td><td>{{ s.updated_at?.slice(0,16).replace('T',' ') }}</td></tr>
            <tr v-if="!secrets.length"><td colspan="4" class="empty">暂无密钥</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card section">
        <div class="section-title">内容安全扫描</div>
        <div class="section-sub">文档上传时自动检测违规内容与敏感信息</div>
        <table>
          <thead><tr><th>文档</th><th>状态</th><th>发现项</th><th>时间</th></tr></thead>
          <tbody>
            <tr v-for="scan in scans" :key="scan.id">
              <td>#{{ scan.doc_id || '-' }}</td>
              <td><span :class="scan.status === 'clean' ? 'tag tag-green' : scan.status === 'blocked' ? 'tag tag-red' : 'tag tag-amber'">{{ scan.status }}</span></td>
              <td>{{ scan.findings?.length || 0 }} 项</td>
              <td>{{ scan.created_at?.slice(0,16).replace('T',' ') }}</td>
            </tr>
            <tr v-if="!scans.length"><td colspan="4" class="empty">暂无扫描记录</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">用户组与批量授权</div>
        <div class="row">
          <input v-model="groupForm.name" class="input" placeholder="组名" />
          <input v-model="groupForm.user_ids" class="input" placeholder="用户 ID，逗号分隔" />
          <button class="btn btn-primary" @click="createGroup">创建</button>
        </div>
        <table style="margin-top:14px">
          <thead><tr><th>组名</th><th>成员数</th></tr></thead>
          <tbody>
            <tr v-for="g in groups" :key="g.id"><td>{{ g.name }}</td><td>{{ g.members?.length || 0 }}</td></tr>
            <tr v-if="!groups.length"><td colspan="2" class="empty">暂无用户组</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card section">
        <div class="section-title">订阅与计费</div>
        <div v-if="subscription" class="plan">
          <strong>{{ subscription.plan }}</strong>
          <span>{{ subscription.status }} · {{ subscription.amount_cents / 100 }} {{ subscription.currency }}/期</span>
        </div>
        <div class="row" style="margin-top:12px">
          <button class="btn" @click="checkout('trial')">试用版</button>
          <button class="btn btn-primary" @click="checkout('team')">团队版 ¥199/月</button>
          <button class="btn" @click="checkout('enterprise')">企业版 ¥999/月</button>
        </div>
        <div class="section-title" style="margin-top:16px">订单与发票</div>
        <div v-for="o in orders" :key="o.id" class="row-item"><span>{{ o.order_no }}</span><span>¥{{ o.amount_cents / 100 }} · {{ o.status }}</span></div>
        <div v-if="!orders.length" class="empty">暂无订单</div>
        <div v-for="i in invoices" :key="i.id" class="row-item"><span>{{ i.invoice_no }}</span><span>¥{{ i.amount_cents / 100 }} · {{ i.status }}</span></div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="row-between">
          <div><div class="section-title">SLA 告警</div><div class="section-sub">指标超阈值自动触发事件</div></div>
          <button class="btn btn-sm" @click="evaluate">立即评估</button>
        </div>
        <div class="row">
          <input v-model="ruleForm.name" class="input" placeholder="规则名称" />
          <select v-model="ruleForm.metric" class="select compact">
            <option value="query_errors">无命中查询</option><option value="avg_latency">平均延迟</option><option value="cost">成本</option>
          </select>
          <input v-model.number="ruleForm.threshold" class="input compact" type="number" placeholder="阈值" />
          <button class="btn btn-primary" @click="createRule">创建</button>
        </div>
        <div v-for="rule in rules" :key="rule.id" class="row-item">
          <span>{{ rule.name }}</span><span>{{ rule.metric }} {{ rule.operator }} {{ rule.threshold }}</span>
        </div>
        <div v-for="event in events.slice(0,10)" :key="event.id" class="row-item"><span>{{ event.message }}</span><span class="tag tag-red">{{ event.status }}</span></div>
      </div>

      <div class="card section">
        <div class="section-title">问答缓存与灰度开关</div>
        <div class="row-between"><span>缓存条目 {{ cache.entries }} · 命中 {{ cache.hits }} · 有效 {{ cache.active }}</span><button class="btn btn-sm" @click="clearCache">清理缓存</button></div>
        <div class="row" style="margin-top:14px">
          <input v-model="flagForm.key" class="input" placeholder="开关标识，如 new_chat_ui" />
          <input v-model.number="flagForm.rollout_percentage" class="input compact" type="number" placeholder="灰度 %" />
          <button class="btn btn-primary" @click="createFlag">创建</button>
        </div>
        <div v-for="flag in flags" :key="flag.id" class="row-item">
          <span>{{ flag.key }} · {{ flag.rollout_percentage }}%</span>
          <button class="btn btn-sm" @click="toggleFlag(flag)">{{ flag.enabled ? '关闭' : '开启' }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.row-item { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 9px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.input.compact, .select.compact { max-width: 130px; padding: 8px; font-size: 12px; }
.plan { display: flex; justify-content: space-between; align-items: center; background: #eff6ff; border-radius: 8px; padding: 14px; }
.plan strong { font-size: 18px; }
.plan span { color: var(--muted); font-size: 12px; }
</style>

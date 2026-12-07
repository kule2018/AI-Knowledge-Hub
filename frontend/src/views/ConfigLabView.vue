<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { enterpriseApi } from '../api'
import type { ConfigExperiment, RetrievalConfig } from '../types'

const configs = ref<RetrievalConfig[]>([])
const experiments = ref<ConfigExperiment[]>([])
const toast = ref('')
const configForm = ref({ name: '', config: '{"top_k": 5, "use_rerank": true, "temperature": 0.2}' })
const expForm = ref({ name: '', config_a_id: 0, config_b_id: 0 })

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  configs.value = await enterpriseApi.configs()
  experiments.value = await enterpriseApi.experiments()
  if (!expForm.value.config_a_id && configs.value.length > 1) {
    expForm.value.config_a_id = configs.value[0].id
    expForm.value.config_b_id = configs.value[1].id
  }
}

async function createConfig() {
  if (!configForm.value.name.trim()) return
  let config = {}
  try { config = JSON.parse(configForm.value.config) } catch { notify('配置 JSON 格式错误'); return }
  await enterpriseApi.createConfig({ name: configForm.value.name, config })
  configForm.value.name = ''
  await load()
  notify('配置版本已创建')
}

async function activate(id: number) {
  await enterpriseApi.activateConfig(id)
  await load()
  notify('配置已激活')
}

async function createExp() {
  if (!expForm.value.name.trim() || !expForm.value.config_a_id || !expForm.value.config_b_id) return
  await enterpriseApi.createExperiment(expForm.value)
  expForm.value.name = ''
  await load()
  notify('A/B 实验已创建')
}

async function finish(exp: ConfigExperiment, winner: number) {
  await enterpriseApi.finishExperiment(exp.id, winner)
  await load()
  notify(`实验已结束，胜出配置 #${winner}`)
}

function configName(id: number) {
  return configs.value.find((c) => c.id === id)?.name || `#${id}`
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="配置版本化与 A/B" subtitle="Prompt、Top-K、Reranker 权重等配置可回滚、可对比评测" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">新建配置版本</div>
        <div class="section-sub">同名配置自动递增版本号，可随时激活回滚</div>
        <div class="field"><label>配置名称</label><input v-model="configForm.name" class="input" placeholder="例如：default-retrieval" /></div>
        <div class="field"><label>配置内容（JSON）</label><textarea v-model="configForm.config" class="textarea" rows="5" /></div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createConfig">保存版本</button>
      </div>

      <div class="card section">
        <div class="section-title">A/B 实验</div>
        <div class="section-sub">结合评测中心对比两个配置版本的 Recall@K 与延迟</div>
        <div class="field"><label>实验名称</label><input v-model="expForm.name" class="input" placeholder="例如：rerank 开关对比" /></div>
        <div class="row">
          <div class="field" style="flex:1"><label>配置 A</label>
            <select v-model.number="expForm.config_a_id" class="select"><option v-for="c in configs" :key="c.id" :value="c.id">{{ c.name }} v{{ c.version }}</option></select>
          </div>
          <div class="field" style="flex:1"><label>配置 B</label>
            <select v-model.number="expForm.config_b_id" class="select"><option v-for="c in configs" :key="c.id" :value="c.id">{{ c.name }} v{{ c.version }}</option></select>
          </div>
        </div>
        <button class="btn btn-primary" style="margin-top:14px" @click="createExp">创建实验</button>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">配置版本</div>
      <table>
        <thead><tr><th>名称</th><th>版本</th><th>配置</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="c in configs" :key="c.id">
            <td>{{ c.name }}</td><td>v{{ c.version }}</td>
            <td class="mono" style="font-size:11px; max-width:360px; overflow:hidden; text-overflow:ellipsis">{{ JSON.stringify(c.config) }}</td>
            <td><span :class="c.status === 'active' ? 'tag tag-green' : 'tag tag-gray'">{{ c.status }}</span></td>
            <td>{{ c.created_at?.slice(0, 16).replace('T', ' ') }}</td>
            <td><button class="btn btn-sm" :disabled="c.status === 'active'" @click="activate(c.id)">激活</button></td>
          </tr>
          <tr v-if="!configs.length"><td colspan="6" class="empty">暂无配置版本</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card section">
      <div class="section-title">实验记录</div>
      <table>
        <thead><tr><th>实验</th><th>配置 A</th><th>配置 B</th><th>状态</th><th>结果</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="exp in experiments" :key="exp.id">
            <td>{{ exp.name }}</td><td>{{ configName(exp.config_a_id) }}</td><td>{{ configName(exp.config_b_id) }}</td>
            <td><span :class="exp.status === 'finished' ? 'tag tag-green' : 'tag tag-amber'">{{ exp.status }}</span></td>
            <td>{{ exp.metrics?.winner ? `胜出 #${exp.metrics.winner}` : '-' }}</td>
            <td v-if="exp.status !== 'finished'">
              <button class="btn btn-sm" @click="finish(exp, exp.config_a_id)">选 A</button>
              <button class="btn btn-sm" @click="finish(exp, exp.config_b_id)">选 B</button>
            </td>
            <td v-else>-</td>
          </tr>
          <tr v-if="!experiments.length"><td colspan="6" class="empty">暂无实验</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

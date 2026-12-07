<script setup lang="ts">
import { onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { baseTemplateApi, pluginApi } from '../api'
import type { BaseTemplate } from '../types'

const templates = ref<BaseTemplate[]>([])
const browserScript = ref('')
const ideManifest = ref('')
const pluginDocs = ref('')
const toast = ref('')

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  templates.value = await baseTemplateApi.list()
  browserScript.value = await pluginApi.browserScript()
  ideManifest.value = await pluginApi.ideManifest()
  pluginDocs.value = await pluginApi.docs()
}

async function apply(template: BaseTemplate) {
  const result = await baseTemplateApi.apply(template.id)
  notify(`已创建「${result.name}」，含 ${result.categories} 个分类、${result.tags} 个标签`)
}

async function copy(text: string, label: string) {
  await navigator.clipboard.writeText(text)
  notify(`${label}已复制`)
}

function download(text: string, filename: string) {
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="知识库模板与插件" subtitle="一键搭建行业知识库，在浏览器与 IDE 中随时触达" />

    <div class="card section">
      <div class="section-title">行业知识库模板</div>
      <div class="section-sub">应用后自动创建知识库骨架、分类与标签</div>
      <div class="grid grid-2">
        <div v-for="t in templates" :key="t.id" class="template">
          <div class="row-between">
            <strong>{{ t.name }}</strong>
            <span class="tag">{{ t.category }}</span>
          </div>
          <p>{{ t.description }}</p>
          <div>
            <span v-for="c in t.categories" :key="c" class="chip">{{ c }}</span>
          </div>
          <button class="btn btn-sm btn-primary" style="margin-top:10px" @click="apply(t)">一键应用</button>
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">浏览器插件</div>
        <div class="section-sub">粘贴脚本到任意网页控制台，选中文字按 Alt+K 即可问答</div>
        <pre class="code script">{{ browserScript }}</pre>
        <div class="row" style="margin-top:12px">
          <button class="btn btn-sm" @click="copy(browserScript, '脚本')">复制脚本</button>
          <button class="btn btn-sm" @click="download(browserScript, 'kh-browser-plugin.js')">下载</button>
        </div>
      </div>

      <div class="card section">
        <div class="section-title">IDE 插件</div>
        <div class="section-sub">VS Code 扩展 manifest 起点，配置 API 地址与令牌即可使用</div>
        <pre class="code script">{{ ideManifest }}</pre>
        <div class="row" style="margin-top:12px">
          <button class="btn btn-sm" @click="copy(ideManifest, 'manifest')">复制</button>
          <button class="btn btn-sm" @click="download(ideManifest, 'package.json')">下载 manifest</button>
        </div>
      </div>
    </div>

    <div class="card section">
      <div class="section-title">接入说明</div>
      <pre class="code">{{ pluginDocs }}</pre>
    </div>
  </div>
</template>

<style scoped>
.template { border: 1px solid var(--border); border-radius: 9px; padding: 14px; }
.template p { color: var(--muted); font-size: 12px; margin: 8px 0; line-height: 1.6; }
.code { background: #0f172a; color: #dbeafe; border-radius: 8px; padding: 14px; font-size: 11px; line-height: 1.6; white-space: pre-wrap; overflow-x: auto; }
.script { max-height: 220px; overflow-y: auto; }
</style>

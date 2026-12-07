<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PageHeader from '../components/PageHeader.vue'
import { collabApi } from '../api'
import type {
  AnswerCandidate, DocComment, OnboardingTask, PermissionRequest, QualityAudit,
  SearchHot, TeamSpace, TenantHealth, UsageReport,
} from '../types'

const requests = ref<PermissionRequest[]>([])
const hot = ref<SearchHot[]>([])
const history = ref<Array<{ query: string; result_count: number }>>([])
const teams = ref<TeamSpace[]>([])
const health = ref<TenantHealth[]>([])
const reports = ref<UsageReport[]>([])
const audits = ref<QualityAudit[]>([])
const onboarding = ref<OnboardingTask[]>([])
const candidates = ref<AnswerCandidate[]>([])
const shares = ref<any[]>([])
const toast = ref('')

const teamForm = ref({ name: '', description: '' })
const auditForm = ref({ doc_id: 0, score: 90, result: 'passed', note: '' })
const candidateForm = ref({ question: '', content: '' })
const onboardingProgress = computed(() => {
  if (!onboarding.value.length) return 0
  return Math.round((onboarding.value.filter((t) => t.completed).length / onboarding.value.length) * 100)
})

function notify(text: string) {
  toast.value = text
  window.setTimeout(() => (toast.value = ''), 2600)
}

async function load() {
  const [r, h, hist, t, he, rep, a, o, c, s] = await Promise.all([
    collabApi.permissionRequests(), collabApi.searchHot(), collabApi.searchHistory(),
    collabApi.teams(), collabApi.tenantHealth(), collabApi.usageReports(),
    collabApi.qualityAudits(), collabApi.onboarding(), collabApi.answerCandidates(), collabApi.listShares(),
  ])
  requests.value = r; hot.value = h; history.value = hist; teams.value = t
  health.value = he; reports.value = rep; audits.value = a; onboarding.value = o
  candidates.value = c; shares.value = s
}

async function decide(row: PermissionRequest, approved: boolean) {
  await collabApi.decidePermission(row.id, approved)
  await load()
  notify(approved ? '申请已通过' : '申请已拒绝')
}

async function createTeam() {
  if (!teamForm.value.name.trim()) return
  await collabApi.createTeam(teamForm.value)
  teamForm.value = { name: '', description: '' }
  await load()
  notify('团队空间已创建')
}

async function refreshHealth() {
  await collabApi.refreshTenantHealth()
  await load()
  notify('租户健康分已刷新')
}

async function createReport() {
  await collabApi.createUsageReport()
  await load()
  notify('使用报告已生成')
}

async function createAudit() {
  if (!auditForm.value.doc_id) return
  await collabApi.createQualityAudit(auditForm.value.doc_id, {
    score: auditForm.value.score, result: auditForm.value.result, note: auditForm.value.note,
  })
  auditForm.value = { doc_id: 0, score: 90, result: 'passed', note: '' }
  await load()
  notify('巡检记录已创建')
}

async function completeTask(id: number) {
  await collabApi.completeOnboarding(id)
  await load()
}

async function addCandidate() {
  if (!candidateForm.value.question || !candidateForm.value.content) return
  await collabApi.createAnswerCandidate(candidateForm.value)
  candidateForm.value = { question: '', content: '' }
  await load()
  notify('候选答案已添加')
}

async function selectCandidate(id: number) {
  await collabApi.selectAnswerCandidate(id)
  await load()
  notify('已标记为最佳答案')
}

async function copyShare(token: string) {
  await navigator.clipboard.writeText(`${window.location.origin}/share/${token}`)
  notify('分享链接已复制')
}

async function copyReport(text: string) {
  await navigator.clipboard.writeText(text)
  notify('报告已复制')
}

onMounted(load)
</script>

<template>
  <div>
    <div v-if="toast" class="toast">✓ {{ toast }}</div>
    <PageHeader title="协作与精细化运营" subtitle="评论协作、权限审批、搜索洞察、团队空间与客户成功" />

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">权限申请审批</div>
        <table>
          <thead><tr><th>用户</th><th>知识库</th><th>理由</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in requests" :key="row.id">
              <td>#{{ row.user_id }}</td><td>#{{ row.base_id || '-' }}</td><td>{{ row.reason || '-' }}</td>
              <td><span :class="row.status === 'approved' ? 'tag tag-green' : row.status === 'rejected' ? 'tag tag-red' : 'tag tag-amber'">{{ row.status }}</span></td>
              <td v-if="row.status === 'pending'">
                <button class="btn btn-sm btn-primary" @click="decide(row, true)">通过</button>
                <button class="btn btn-sm btn-danger" @click="decide(row, false)">拒绝</button>
              </td>
              <td v-else>-</td>
            </tr>
            <tr v-if="!requests.length"><td colspan="5" class="empty">暂无权限申请</td></tr>
          </tbody>
        </table>
      </div>

      <div class="card section">
        <div class="section-title">搜索洞察</div>
        <div class="section-sub">热词与最近搜索，辅助优化知识结构</div>
        <div>
          <span v-for="item in hot" :key="item.query" class="chip">{{ item.query }} · {{ item.count }}</span>
          <span v-if="!hot.length" class="empty">暂无热词</span>
        </div>
        <div class="section-title" style="margin-top:16px">最近搜索</div>
        <div v-for="(item, i) in history.slice(0, 8)" :key="i" class="row-item"><span>{{ item.query }}</span><span>{{ item.result_count }} 条结果</span></div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">团队空间与受控共享</div>
        <div class="row">
          <input v-model="teamForm.name" class="input" placeholder="团队名称" />
          <input v-model="teamForm.description" class="input" placeholder="说明" />
          <button class="btn btn-primary" @click="createTeam">创建</button>
        </div>
        <div v-for="team in teams" :key="team.id" class="row-item"><span>{{ team.name }}</span><span>{{ team.members.length }} 人</span></div>
        <div v-if="!teams.length" class="empty">暂无团队空间</div>
      </div>

      <div class="card section">
        <div class="row-between">
          <div><div class="section-title">客户成功</div><div class="section-sub">租户健康分与使用报告</div></div>
          <div class="row"><button class="btn btn-sm" @click="refreshHealth">刷新</button><button class="btn btn-sm" @click="createReport">生成报告</button></div>
        </div>
        <div v-for="h in health" :key="h.period + h.score" class="health">
          <strong>{{ h.period }}</strong>
          <span>健康分 {{ h.score }} · 问答 {{ h.queries }} · 评分 {{ h.feedback_avg }}</span>
          <span :class="h.risk === 'high' ? 'tag tag-red' : h.risk === 'medium' ? 'tag tag-amber' : 'tag tag-green'">{{ h.risk }}</span>
        </div>
        <div v-for="report in reports.slice(0, 3)" :key="report.id" class="row-item"><span>{{ report.period }} 报告</span><button class="btn btn-sm" @click="copyReport(report.content)">复制</button></div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">知识质量巡检</div>
        <div class="row">
          <input v-model.number="auditForm.doc_id" class="input compact" type="number" placeholder="文档 ID" />
          <input v-model.number="auditForm.score" class="input compact" type="number" placeholder="评分" />
          <button class="btn btn-primary" @click="createAudit">记录巡检</button>
        </div>
        <div v-for="a in audits.slice(0, 8)" :key="a.id" class="row-item">
          <span>文档 #{{ a.doc_id }}</span>
          <span>{{ a.score }} 分 · {{ a.result }}</span>
        </div>
        <div v-if="!audits.length" class="empty">暂无巡检记录</div>
      </div>

      <div class="card section">
        <div class="section-title">新手引导</div>
        <div class="section-sub">完成进度 {{ onboardingProgress }}%</div>
        <div class="progress"><span :style="{ width: `${onboardingProgress}%` }" /></div>
        <div v-for="task in onboarding" :key="task.id" class="row-item">
          <span>{{ task.title }}</span>
          <button v-if="!task.completed" class="btn btn-sm" @click="completeTask(task.id)">完成</button>
          <span v-else class="tag tag-green">已完成</span>
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card section">
        <div class="section-title">答案质量标注</div>
        <div class="row">
          <input v-model="candidateForm.question" class="input" placeholder="问题" />
          <input v-model="candidateForm.content" class="input" placeholder="候选答案" />
          <button class="btn btn-primary" @click="addCandidate">添加</button>
        </div>
        <div v-for="c in candidates.slice(0, 10)" :key="c.id" class="row-item">
          <span>{{ c.question }}</span>
          <button v-if="!c.selected" class="btn btn-sm" @click="selectCandidate(c.id)">选为最佳</button>
          <span v-else class="tag tag-green">最佳</span>
        </div>
      </div>

      <div class="card section">
        <div class="section-title">问答分享</div>
        <div v-for="s in shares.slice(0, 10)" :key="s.token" class="row-item">
          <span class="clamp">{{ s.question }}</span>
          <button class="btn btn-sm" @click="copyShare(s.token)">复制链接</button>
        </div>
        <div v-if="!shares.length" class="empty">暂无分享，可在问答页生成分享链接</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.row-item { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 9px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.input.compact { max-width: 130px; padding: 8px; font-size: 12px; }
.health { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid #f1f5f9; font-size: 12px; }
.progress { height: 8px; background: #eef2f7; border-radius: 999px; margin: 12px 0; overflow: hidden; }
.progress span { display: block; height: 100%; background: var(--primary); }
.clamp { max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>

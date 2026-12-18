<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  ArrowRight,
  ArrowUpRight,
  Activity,
  Beaker,
  BookOpen,
  Braces,
  Check,
  ChartNoAxesCombined,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Clock3,
  Code2,
  Download,
  FileCode2,
  FlaskConical,
  GitCompareArrows,
  GitBranch,
  History,
  Layers3,
  LoaderCircle,
  Monitor,
  Moon,
  Play,
  Plus,
  RefreshCw,
  ScanLine,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Sun,
  WandSparkles,
  X,
} from 'lucide-vue-next'
import CodeBlock from './CodeBlock.vue'
import AgentFlow from './AgentFlow.vue'
import RelationPanel from './RelationPanel.vue'
import PerformancePanel from './PerformancePanel.vue'
import RelationProof from './RelationProof.vue'
import ExperimentCenter from './ExperimentCenter.vue'
import TestTimeline from './TestTimeline.vue'
import PairDemo from './PairDemo.vue'

type AnyData = Record<string, any>

/* ───────────── 主题 ───────────── */
type Theme = 'light' | 'dark' | 'system'
const THEME_KEY = 'algocheck-theme'
const theme = ref<Theme>((localStorage.getItem(THEME_KEY) as Theme) || 'system')
const themeOrder: Theme[] = ['system', 'light', 'dark']
const themeLabel: Record<Theme, string> = { system: '跟随系统', light: '浅色', dark: '深色' }
function applyTheme(next: Theme) {
  if (next === 'system') document.documentElement.removeAttribute('data-theme')
  else document.documentElement.dataset.theme = next
}
watch(
  theme,
  (next) => {
    localStorage.setItem(THEME_KEY, next)
    applyTheme(next)
  },
  { immediate: true },
)
function cycleTheme() {
  theme.value = themeOrder[(themeOrder.indexOf(theme.value) + 1) % themeOrder.length]
}

/* ───────────── 状态 ───────────── */
const health = ref<AnyData>({}),
  presets = ref<AnyData[]>([]),
  history = ref<AnyData[]>([])
const page = ref('workbench'),
  mode = ref('generate'),
  provider = ref('demo'),
  preset = ref('pairs')
const modelProfile = ref('school')
const difficulty = ref('中等'),
  scale = ref(100),
  topic = ref('排序、双指针与数对计数')
const statement = ref(''),
  candidate = ref(''),
  draft = ref<AnyData | null>(null),
  job = ref<AnyData | null>(null)
const pending = ref(false),
  error = ref(''),
  tab = ref('overview'),
  codeTab = ref('candidate')
const sharedFault = ref(false),
  metamorphic = ref(true),
  liveRules = ref(false),
  relationChoice = ref('auto'),
  measureScale = ref(false)
const templates: Record<string, Record<string, string>> = {
  array_k: {
    pairs: '和不超过 K 的下标对数',
    segments: '两段最大和 · 每段至多 K 项，中间至少空一项',
  },
  array: { subarray: '非空连续子数组的最大和' },
  string: { unique: '最长无重复子串长度' },
}
const injectFault = ref(true),
  autoRepair = ref(true),
  seed = ref(42),
  testCount = ref(60),
  strategy = ref('shrink')
const settings = ref(false),
  testFilter = ref('all'),
  testQuery = ref(''),
  selectedTest = ref<AnyData | null>(null)
const historyQuery = ref(''),
  historyStatus = ref('all'),
  historyProvider = ref('all')
const booting = ref(true)
const source = ref<EventSource | null>(null)
let poll: ReturnType<typeof setInterval> | undefined
let loadingJob = false
const busy = computed(() => pending.value || ['queued', 'running'].includes(job.value?.status))
const activePreset = computed(() => presets.value.find((p) => p.id === preset.value))
const profileReady = computed(() => health.value.profiles?.find((p: AnyData) => p.id === modelProfile.value)?.ready ?? health.value.model_configured)
const liveReady = computed(() => profileReady.value && health.value.docker?.ready)
function modelLabel(record: AnyData) {
  if (record.provider === 'demo') return '内置演示'
  const profile = health.value.profiles?.find((p: AnyData) => p.id === record.model_profile)
  if (profile) return profile.label
  const { solver, reference } = record.model_roles || {}
  if (solver && reference && solver !== reference) return solver + ' · ' + reference
  return solver || (record.model_profile ? '在线模型' : '学校模型')
}
const metrics = computed(() => job.value?.metrics || {})
const running = computed(() => ['queued', 'running'].includes(job.value?.status))
const canResume = computed(() => job.value?.provider === 'live' && job.value.request &&
  ['error', 'interrupted'].includes(job.value.status))

// Older runs kept the last shrunk example after a different problem arose.
const unresolved = computed(() => {
  const d = job.value
  if (!d || d.status === 'passed') return null
  if ('current_failure' in d) return d.current_failure
  return d.tests?.find((r: AnyData) => !r.passed && r.round === (d.metrics?.repair_rounds ?? d.round ?? 0))
})
const failed = computed(() => {
  const d = job.value
  const current = unresolved.value
  if (current) {
    if (
      current.phase === '独立复检' ||
      current.expected != null ||
      current.round !== d?.minimal_failure?.round
    )
      return current
    return d?.minimal_failure || current
  }
  return d?.minimal_failure || d?.failure
})
const evidenceTitle = computed(() => {
  if (!unresolved.value) return job.value?.status === 'passed' ? '已修复的反例' : '历史反例'
  if (failed.value?.phase === '独立复检') return '独立复检发现异常'
  const kind = failed.value?.failure_kind
  if (kind === 'relation_violation') return '变形测试未通过'
  if (kind === 'relation_execution') return '变形测试出现执行或输出异常'
  if (kind === 'sample_conflict') return '两份程序结果一致，与样例答案冲突'
  if (kind?.endsWith('invalid_output'))
    return (kind.startsWith('candidate') ? '待检程序' : '参考程序') + '未输出单个整数'
  if (kind?.endsWith('timeout')) return '程序执行超时'
  if (kind?.endsWith('runtime_error')) return '程序运行出错'
  if (kind?.endsWith('output_limit')) return '程序输出超过限制'
  if (
    failed.value?.expected != null &&
    failed.value.candidate.stdout.trim() === failed.value.reference.stdout.trim() &&
    failed.value.candidate.status === 'ok' &&
    failed.value.reference.status === 'ok'
  )
    return '两份程序结果一致，与样例答案冲突'
  return '未通过的用例'
})
const noEvidenceTitle = computed(() => {
  if (running.value) return '正在验证程序'
  if (job.value?.status === 'passed') return '全部用例通过'
  return job.value?.verdict || stateText(job.value?.status)
})

/* ───────────── 测试用例筛选 ───────────── */
const testFilters = [
  { id: 'all', name: '全部' },
  { id: 'failed', name: '各轮失败' },
  { id: 'holdout', name: '独立复检' },
  { id: 'relations', name: '变形测试' },
]
function outstanding(r: AnyData) {
  return !r.passed && (r.phase === '独立复检' || r.round === metrics.value.repair_rounds)
}
const remaining = computed(() =>
  job.value?.status === 'needs_review' ? job.value.tests.filter(outstanding) : [],
)
async function showRemaining() {
  testQuery.value = ''
  testFilter.value = 'remaining'
  tab.value = 'tests'
  await nextTick()
  document.getElementById('tab-tests')?.focus()
}
const tests = computed(() => {
  const q = testQuery.value.trim().toLowerCase()
  return (job.value?.tests || []).filter((r: AnyData) => {
    if (testFilter.value === 'failed' && r.passed) return false
    if (testFilter.value === 'remaining' && !outstanding(r)) return false
    if (testFilter.value === 'relations' && !r.relation) return false
    if (testFilter.value === 'holdout' && r.phase !== '独立复检') return false
    if (!q) return true
    const haystack = [
      r.category,
      r.phase,
      r.input,
      r.candidate?.stdout,
      r.reference?.stdout,
      r.relation?.name,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return haystack.includes(q)
  })
})
const testTotal = computed(() => job.value?.tests?.length || 0)

/* ───────────── 运行记录筛选 ───────────── */
const historyFiltered = computed(() => {
  const q = historyQuery.value.trim().toLowerCase()
  return history.value.filter((r: AnyData) => {
    if (historyStatus.value !== 'all' && r.status !== historyStatus.value) return false
    if (historyProvider.value !== 'all' && r.provider !== historyProvider.value) return false
    if (!q) return true
    return (r.title + ' ' + r.id).toLowerCase().includes(q)
  })
})

const historyPassedCount = computed(() => history.value.filter((r: AnyData) => r.status === 'passed').length)
const historyLiveCount = computed(() => history.value.filter((r: AnyData) => r.provider === 'live').length)
const historyPassRate = computed(() => {
  const finished = history.value.filter((r: AnyData) => ['passed', 'needs_review'].includes(r.status))
  return finished.length ? Math.round((historyPassedCount.value / finished.length) * 100) + '%' : '—'
})

const repairIndex = ref(-1)
const lastRepair = computed(() => job.value?.repairs?.at(repairIndex.value))
const shrinks = computed<AnyData[]>(() => {
  const steps = job.value?.shrinks || []
  return steps.filter((s: AnyData) => s.round === failed.value?.round && failed.value?.phase !== '独立复检')
})
const liveTopic = ref('排序、双指针与数对计数'),
  liveStatement = ref('')
let generation = 0,
  opened = 0
watch(
  [mode, provider, preset, topic, statement, difficulty, scale, modelProfile],
  () => {
    generation++
    draft.value = null
  },
  { flush: 'sync' },
)
watch(
  [provider, preset, injectFault],
  () => {
    sharedFault.value = false
  },
  { flush: 'sync' },
)
watch(() => draft.value?.id, () => {
  liveRules.value = draft.value?.mode === 'generate'
})
watch(() => [draft.value?.id, draft.value?.problem?.input_kind, draft.value?.problem?.statement],
  () => { relationChoice.value = 'auto' })
watch(page, (next) => {
  window.history.replaceState(
    null,
    '',
    next !== 'workbench'
      ? '?page=' + next
      : next === 'workbench' && job.value
        ? '?job=' + encodeURIComponent(job.value.id)
        : location.pathname,
  )
  window.scrollTo(0, 0)
})
watch(
  () => job.value?.id,
  () => {
    logLimit.value = null
    logAgent.value = ''
    testQuery.value = ''
    testFilter.value = 'all'
  },
)

const logLimit = ref<number | null>(null)
const logAgent = ref('')
const playbackEvents = computed<AnyData[]>(
  () => job.value?.events?.slice(0, logLimit.value ?? undefined) || [],
)
const reversedEvents = computed(() =>
  playbackEvents.value.filter((e) => !logAgent.value || logAgent.value === e.agent).reverse(),
)
const agentStates = computed(() => Object.fromEntries(playbackEvents.value.map((e) => [e.agent, e.status])))
const statusNames: Record<string, string> = { running: '执行中', complete: '完成', error: '异常' }
const agentNames: Record<string, string> = {
  author: '题目审查',
  solver: '高效解',
  reference: '参考解',
  tester: '双解对拍',
  critic: '诊断修复',
  shrinker: '反例缩减',
  relation: '变形测试',
  system: '系统',
}
function agentName(id: string) {
  return agentNames[id] || id
}

const codeVariant = computed({
  get: () => (!injectFault.value ? 'good' : sharedFault.value ? 'shared' : 'bad'),
  set: (v: string) => {
    injectFault.value = v !== 'good'
    sharedFault.value = v === 'shared'
  },
})
const bugNames: Record<string, string> = {
  pairs: '漏掉等号',
  unique: '窗口左边界回退',
  subarray: '允许选择空数组',
}
const overviewRelation = computed(
  () => failed.value?.relation || job.value?.repairs?.[0]?.evidence?.relation,
)
const shrinkStep = ref(-1)
watch(
  () => [job.value?.id, job.value?.shrinks?.length].join('/'),
  () => {
    shrinkStep.value = -1
  },
)
const viewedStep = computed(() => shrinks.value.at(shrinkStep.value))

function stateText(s: string) {
  return (
    (
      {
        passed: '测试通过',
        needs_review: '未通过',
        running: '运行中',
        queued: '等待执行',
        error: '执行异常',
        interrupted: '运行中断',
      } as AnyData
    )[s] || s
  )
}
function timeText(raw: string) {
  return new Date(raw).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}
async function api(path: string, init?: RequestInit) {
  const response = await fetch('/api' + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : '请检查题目和测试参数')
  }
  return response.json()
}
async function refreshHealth() {
  try {
    health.value = await api('/health')
  } catch {
    error.value = '无法连接后端，请确认本地服务已启动'
  }
}
function showHistory() {
  page.value = 'history'
  void refreshHistory()
}
async function refreshHistory() {
  history.value = await api('/jobs')
}
function newTask(nextMode?: string) {
  if (busy.value) return
  source.value?.close()
  ++opened
  job.value = null
  draft.value = null
  page.value = 'workbench'
  tab.value = 'overview'
  error.value = ''
  candidate.value = ''
  window.history.replaceState(null, '', location.pathname)
  if (nextMode) mode.value = nextMode
}
function choosePreset() {
  draft.value = null
  if (activePreset.value) {
    topic.value = activePreset.value.topic
    statement.value = activePreset.value.problem.statement
  }
}
function changeProvider(next: string) {
  if (provider.value === next) return
  if (provider.value === 'live') {
    liveTopic.value = topic.value
    liveStatement.value = statement.value
  }
  provider.value = next
  error.value = ''
  if (next === 'demo') {
    if (strategy.value === 'single') strategy.value = 'shrink'
    choosePreset()
  } else {
    topic.value = liveTopic.value
    statement.value = liveStatement.value
  }
}
async function createDraft() {
  pending.value = true
  error.value = ''
  draft.value = null
  const token = ++generation
  try {
    const result = await api('/drafts', {
      method: 'POST',
      body: JSON.stringify({
        mode: mode.value,
        provider: provider.value,
        model_profile: modelProfile.value,
        preset: preset.value,
        topic: mode.value === 'generate' ? topic.value : '',
        difficulty: difficulty.value,
        scale: mode.value === 'generate' ? scale.value : 100,
        statement: mode.value === 'diagnose' ? statement.value : '',
      }),
    })
    if (token === generation) draft.value = result
    else error.value = '设置已更改，请重新生成题面。'
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}
async function start() {
  if (!draft.value) return
  pending.value = true
  error.value = ''
  try {
    const r = await api('/jobs', {
      method: 'POST',
      body: JSON.stringify({
        draft_id: draft.value.id,
        problem: draft.value.problem,
        candidate: mode.value === 'diagnose' && provider.value === 'live' ? candidate.value : '',
        inject_fault: provider.value === 'demo' && injectFault.value,
        shared_fault:
          provider.value === 'demo' && preset.value === 'pairs' && injectFault.value && sharedFault.value,
        relation_profile:
          provider.value === 'demo'
            ? metamorphic.value
              ? 'auto'
              : 'off'
            : liveRules.value
              ? relationChoice.value
              : 'off',
        performance: provider.value === 'live' && measureScale.value,
        auto_repair: autoRepair.value,
        seed: seed.value,
        test_count: testCount.value,
        strategy: strategy.value,
      }),
    })
    draft.value = null
    tab.value = 'overview'
    await openJob(r.id)
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}
async function resumeJob() {
  if (!job.value || !canResume.value || pending.value) return
  const id = job.value.id
  pending.value = true
  error.value = ''
  try {
    const next = await api('/jobs/' + encodeURIComponent(id) + '/resume', { method: 'POST' })
    if (job.value?.id === id) await openJob(next.id)
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}
async function revise() {
  if (!job.value || running.value) return
  pending.value = true
  try {
    const previous = job.value
    const next = await api('/jobs/' + previous.id + '/revise', { method: 'POST' })
    source.value?.close()
    ++opened
    job.value = null
    mode.value = 'diagnose'
    changeProvider('live')
    candidate.value = previous.candidate ?? previous.request?.candidate ?? ''
    statement.value = next.problem.statement
    preset.value = next.preset
    seed.value = previous.seed ?? 42
    testCount.value = previous.request?.test_count ?? 60
    strategy.value = previous.strategy || 'shrink'
    autoRepair.value = previous.request?.auto_repair ?? true
    modelProfile.value = next.model_profile || 'school'
    draft.value = next
    window.history.replaceState(null, '', location.pathname)
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}
async function syncJob(id: string) {
  if (loadingJob) return
  loadingJob = true
  try {
    const data = await api('/jobs/' + id)
    if (job.value?.id !== id) return
    job.value = data
    if (!['queued', 'running'].includes(data.status)) {
      source.value?.close()
      await refreshHistory()
    }
  } catch (e: any) {
    error.value = e.message
  } finally {
    loadingJob = false
  }
}
async function openJob(id: string) {
  const token = ++opened
  const data = await api('/jobs/' + encodeURIComponent(id))
  if (token !== opened) return
  source.value?.close()
  job.value = data
  page.value = 'workbench'
  selectedTest.value = null
  error.value = ''
  tab.value = 'overview'
  codeTab.value = 'candidate'
  testFilter.value = 'all'
  repairIndex.value = -1
  window.history.replaceState(null, '', '?job=' + encodeURIComponent(id))
  window.scrollTo(0, 0)
  if (['queued', 'running'].includes(job.value!.status)) {
    const stream = new EventSource('/api/jobs/' + id + '/events')
    source.value = stream
    stream.onmessage = () => {
      void syncJob(id)
    }
    stream.addEventListener('done', () => {
      stream.close()
      void syncJob(id)
    })
  }
}
function inspect(row: AnyData) {
  selectedTest.value = row
}
async function sharedChallenge() {
  pending.value = true
  error.value = ''
  try {
    const demo = await api('/drafts', {
      method: 'POST',
      body: JSON.stringify({ provider: 'demo', mode: 'diagnose', preset: 'pairs' }),
    })
    const run = await api('/jobs', {
      method: 'POST',
      body: JSON.stringify({
        draft_id: demo.id,
        problem: demo.problem,
        inject_fault: true,
        shared_fault: true,
        test_count: 16,
        seed: 42,
        strategy: 'shrink',
      }),
    })
    await openJob(run.id)
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}

/* ───────────── 结果 Tab（tablist 语义 + 方向键） ───────────── */
const tabs = [
  { id: 'overview', name: '验证概览', icon: Activity },
  { id: 'code', name: '代码', icon: Code2 },
  { id: 'tests', name: '测试用例', icon: FlaskConical },
  { id: 'diff', name: '代码改动', icon: GitCompareArrows },
]
const tabCounts = computed<Record<string, number>>(() => ({
  tests: testTotal.value,
  diff: job.value?.repairs?.length || 0,
}))
function onTabKeydown(e: KeyboardEvent, index: number) {
  const total = tabs.length
  let next = -1
  if (e.key === 'ArrowRight') next = (index + 1) % total
  else if (e.key === 'ArrowLeft') next = (index - 1 + total) % total
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = total - 1
  if (next < 0) return
  e.preventDefault()
  tab.value = tabs[next].id
  document.getElementById('tab-' + tabs[next].id)?.focus()
}

/* ───────────── 弹窗：Esc 关闭 + 焦点管理 ───────────── */
function closeModals() {
  if (selectedTest.value) selectedTest.value = null
  else if (settings.value) settings.value = false
}
function onKeydown(e: KeyboardEvent) {
  if (!settings.value && !selectedTest.value) return
  if (e.key === 'Escape') {
    e.preventDefault()
    closeModals()
    return
  }
  if (e.key !== 'Tab') return
  const root = document.querySelector<HTMLElement>('.modal')
  if (!root) return
  const items = root.querySelectorAll<HTMLElement>(
    'a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex]:not([tabindex="-1"])',
  )
  if (!items.length) return
  const first = items[0]
  const last = items[items.length - 1]
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault()
    last.focus()
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault()
    first.focus()
  }
}
let restoreFocus: HTMLElement | null = null
watch([settings, selectedTest], async ([s, t]) => {
  const open = Boolean(s || t)
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) {
    restoreFocus = document.activeElement as HTMLElement | null
    await nextTick()
    document.querySelector<HTMLElement>('.modal [data-autofocus]')?.focus()
  } else if (restoreFocus) {
    restoreFocus.focus?.()
    restoreFocus = null
  }
})

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  try {
    void refreshHealth()
    await Promise.all([
      refreshHistory(),
      api('/presets').then((r) => {
        presets.value = r
        if (provider.value === 'demo') choosePreset()
      }),
    ])
    const id = new URLSearchParams(location.search).get('job')
    const section = new URLSearchParams(location.search).get('page')
    if (section && ['experiments', 'history', 'guide'].includes(section)) page.value = section
    else if (id) await openJob(id).catch((e) => (error.value = e.message))
  } catch (e: any) {
    error.value = e.message
  } finally {
    booting.value = false
  }
  poll = setInterval(() => {
    if (running.value && job.value) void syncJob(job.value.id)
  }, 2000)
})
onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
  source.value?.close()
  if (poll) clearInterval(poll)
})
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <a href="/" class="brand"
        ><span class="brand-mark"><Braces :size="22" /><Check class="brand-check" :size="11" /></span
        ><span class="brand-text"
          ><span>Algo<span class="brand-light">Check</span></span>
          <small class="brand-sub">VERIFICATION LAB</small></span
        ></a
      >
      <nav>
        <button
          aria-label="验证工作台"
          :class="{ active: page === 'workbench' }"
          :aria-current="page === 'workbench' ? 'page' : undefined"
          @click="page = 'workbench'"
        >
          <Layers3 :size="18" />验证工作台
        </button>
        <button
          aria-label="实验中心"
          :class="{ active: page === 'experiments' }"
          :aria-current="page === 'experiments' ? 'page' : undefined"
          @click="page = 'experiments'"
        >
          <ChartNoAxesCombined :size="18" />实验中心</button
        ><button
          aria-label="运行记录"
          :class="{ active: page === 'history' }"
          :aria-current="page === 'history' ? 'page' : undefined"
          @click="showHistory"
        >
          <History :size="18" />运行记录<span class="nav-count">{{ history.length }}</span></button
        ><button
          aria-label="项目说明"
          :class="{ active: page === 'guide' }"
          :aria-current="page === 'guide' ? 'page' : undefined"
          @click="page = 'guide'"
        >
          <BookOpen :size="18" />项目说明
        </button>
      </nav>
      <div class="sidebar-divider"></div>
      <div class="workspace-label" v-if="history.length">最近运行</div>
      <div class="recent-runs">
        <button
          v-for="item in history.slice(0, 4)"
          :key="item.id"
          @click="openJob(item.id)"
          :disabled="pending"
          :class="{ current: page === 'workbench' && item.id === job?.id }"
        >
          <i :class="item.status" :title="stateText(item.status)"></i>
          <span>{{ item.title }}</span><small
            >{{ timeText(item.created_at) }} · {{ item.provider === 'demo' ? '演示' : '模型' }}</small
          >
        </button>
      </div>
      <div class="sidebar-foot">
        <div class="sidebar-env-card">
          <div class="sidebar-env-row">
            <span>学校模型</span>
            <span class="env-pill" :class="{ ready: health.model_configured }">
              <i></i>{{ health.model_configured ? health.model || '已就绪' : '未配置' }}
            </span>
          </div>
          <div class="sidebar-env-row">
            <span>Docker 沙箱</span>
            <span class="env-pill" :class="{ ready: health.docker?.ready }">
              <i></i>{{ health.docker?.ready ? '隔离就绪' : '演示模式' }}
            </span>
          </div>
        </div>
      </div>
    </aside>

    <div class="main-shell">
      <header class="topbar">
        <div class="breadcrumb">
          AlgoCheck <ChevronRight :size="14" /><strong>{{
            page === 'experiments'
              ? '实验中心'
              : page === 'history'
                ? '运行记录'
                : page === 'guide'
                  ? '项目说明'
                  : '验证工作台'
          }}</strong>
        </div>
        <div class="top-actions">
          <span class="environment-badge"><span class="status-dot"></span>本地环境</span
          ><button
            class="icon-button"
            :aria-label="'外观：' + themeLabel[theme] + '，点击切换'"
            :title="'外观：' + themeLabel[theme]"
            @click="cycleTheme"
          >
            <Sun v-if="theme === 'light'" :size="18" /><Moon
              v-else-if="theme === 'dark'"
              :size="18"
            /><Monitor v-else :size="18" /></button
          ><button class="icon-button" aria-label="环境配置" @click="settings = true">
            <Settings2 :size="18" />
          </button>
        </div>
      </header>
      <main>
        <div v-if="error" class="alert error-alert" role="alert">
          <CircleAlert :size="18" /><span>{{ error }}</span
          ><button class="icon-button" @click="error = ''" aria-label="关闭错误"><X :size="16" /></button>
        </div>

        <!-- 首屏骨架：数据未到位时不留白 -->
        <div v-if="booting" class="boot-skeleton" aria-hidden="true">
          <div class="skeleton" style="height: 34px; width: 180px; margin-bottom: 24px"></div>
          <div class="mode-grid">
            <div class="skeleton" style="height: 88px"></div>
            <div class="skeleton" style="height: 88px"></div>
          </div>
          <div class="setup-grid">
            <div class="skeleton" style="height: 520px"></div>
            <div class="skeleton" style="height: 520px"></div>
          </div>
        </div>

        <template v-else>
          <ExperimentCenter
            v-if="page === 'experiments'"
            :api="api"
            :busy="busy"
            @challenge="sharedChallenge"
          />
          <template v-if="page === 'workbench'">
            <template v-if="!job">
              <div class="page-heading task-heading">
                <div>
                  <div class="eyebrow"><i></i>MULTI-AGENT VERIFICATION STUDIO</div>
                  <h1>新建任务</h1>
                  <p class="page-sub">独立双解对拍、变形不变量检验、合法反例缩减与自动修复闭环。</p>
                </div>
                <div class="hero-pills" aria-hidden="true">
                  <span class="hero-pill"><Sparkles :size="13" />5 独立 Agent</span>
                  <span class="hero-pill"><GitCompareArrows :size="13" />变形测试</span>
                  <span class="hero-pill"><ShieldCheck :size="13" />Docker 隔离</span>
                </div>
              </div>
              <div class="setup-grid">
                <section class="panel setup-panel">
                  <div class="task-modes" role="group" aria-label="任务类型">
                    <button :aria-pressed="mode === 'generate'" @click="mode = 'generate'">
                      <Sparkles :size="16" />自动出题
                    </button>
                    <button :aria-pressed="mode === 'diagnose'" @click="mode = 'diagnose'">
                      <ScanLine :size="16" />检查已有题目
                    </button>
                  </div>
                  <label class="field-label">运行方式</label>
                  <div class="segmented">
                    <button
                      :class="{ active: provider === 'demo' }"
                      :aria-pressed="provider === 'demo'"
                      @click="changeProvider('demo')"
                    >
                      <Beaker :size="15" />内置演示</button
                    ><button
                      :class="{ active: provider === 'live' }"
                      :aria-pressed="provider === 'live'"
                      @click="changeProvider('live')"
                    >
                      <Activity :size="15" />{{ ['school', 'ecnu_max'].includes(modelProfile) ? '学校模型' : '在线模型' }}
                    </button>
                  </div>
                  <div class="source-note warning" v-if="provider === 'live' && health.ok && !liveReady">
                    <CircleAlert :size="15" />
                    <span
                      >{{
                        !profileReady ? '所选模型还没配置。' : '启动 Docker 后就能运行代码。'
                      }}
                      <button class="text-link" @click="settings = true">查看设置</button>
                    </span>
                  </div>
                  <template v-if="provider === 'demo'"
                    ><label class="field-label">示例题</label
                    ><select v-model="preset" @change="choosePreset">
                      <option v-for="p in presets" :value="p.id">{{ p.title }} · {{ p.topic }}</option>
                    </select></template
                  >
                  <template v-if="mode === 'generate'"
                    ><template v-if="provider === 'live'">
                      <label class="field-label">知识点</label>
                      <input v-model="topic" placeholder="例如前缀和、双指针、动态规划" />
                    </template>
                    <div :class="provider === 'live' ? 'two-fields' : ''">
                      <div v-if="provider === 'live'">
                        <label class="field-label">难度</label>
                        <select v-model="difficulty">
                          <option>入门</option>
                          <option>中等</option>
                          <option>进阶</option>
                        </select>
                      </div>
                      <div>
                        <label class="field-label">最大规模 n</label
                        ><input v-model.number="scale" type="number" min="10" max="10000" />
                      </div></div
                  ></template>
                  <template v-else
                    ><label class="field-label">题面</label
                    ><textarea
                      v-model="statement"
                      :readonly="provider === 'demo'"
                      rows="6"
                      placeholder="输入题意、输入输出格式、范围及样例…"
                    ></textarea
                    ><label v-if="provider === 'live'" class="field-label"
                      >代码 <span>Python · 可选</span></label
                    ><textarea
                      v-if="provider === 'live'"
                      v-model="candidate"
                      class="code-input"
                      rows="5"
                      placeholder="# 留空时自动生成解法"
                    ></textarea>
                  </template>
                  <template v-if="provider === 'demo'">
                    <label class="field-label" for="version">代码版本</label>
                    <select id="version" v-model="codeVariant">
                      <option value="bad">错误版 · {{ bugNames[preset] }}</option>
                      <option value="shared" v-if="preset === 'pairs'">两份代码都忽略负号</option>
                      <option value="good">正确版</option>
                    </select>
                  </template>
                  <div class="run-options">
                    <label v-if="provider === 'demo'">
                      <input type="checkbox" role="switch" v-model="metamorphic" />
                      <span>变形测试</span><small>对比变换前后的答案</small>
                    </label>
                    <label v-if="strategy !== 'single'">
                      <input type="checkbox" role="switch" v-model="autoRepair" />
                      <span>自动修复</span><small>最多 2 轮</small>
                    </label>
                    <label v-if="provider === 'live'">
                      <input type="checkbox" role="switch" v-model="measureScale" />
                      <span>规模测试</span><small>通过复检后测时间和内存</small>
                    </label>
                  </div>
                  <details class="advanced">
                    <summary><Settings2 :size="14" />更多设置 <ChevronRight :size="14" /></summary>
                    <template v-if="provider === 'live'">
                      <label class="field-label" for="model-profile">模型分工</label>
                      <select id="model-profile" v-model="modelProfile">
                        <option v-if="!health.profiles" value="school">学校模型</option>
                        <option v-for="p in health.profiles" :key="p.id" :value="p.id" :disabled="!p.ready">{{ p.label }}</option>
                      </select>
                    </template>
                    <div class="two-fields">
                      <div>
                        <label class="field-label">随机种子</label
                        ><input v-model.number="seed" type="number" min="0" max="2147483647" />
                      </div>
                      <div>
                        <label class="field-label">首轮用例数</label
                        ><input v-model.number="testCount" type="number" min="10" max="200" />
                      </div>
                    </div>
                    <label class="field-label">验证策略</label
                    ><select v-model="strategy">
                      <option value="shrink">对拍并缩减反例</option>
                      <option value="dual">只对拍，保留原始反例</option>
                      <option v-if="provider === 'live'" value="single">单 Agent 自查</option>
                    </select>
                  </details>
                  <button
                    class="primary-button full"
                    @click="createDraft"
                    :disabled="pending || (provider === 'live' && !profileReady)"
                  >
                    <LoaderCircle v-if="pending" class="spin" :size="17" /><WandSparkles
                      v-else
                      :size="17"
                    />{{
                      pending
                        ? '处理中…'
                        : provider === 'demo'
                          ? '预览题目'
                          : mode === 'generate'
                            ? '生成题目'
                            : '解析题面'
                    }}<ArrowRight v-if="!pending" :size="17" />
                  </button>
                </section>

                <div v-if="!draft" class="stage-side">
                  <AgentFlow :preset="provider === 'demo' ? preset : undefined" />
                  <PairDemo
                    v-if="provider === 'demo'"
                    :busy="busy"
                    @run="sharedChallenge"
                    @compare="page = 'experiments'"
                  />
                </div>

                <section v-else class="panel draft-panel">
                  <div class="section-title">
                    <span>确认题目</span>
                  </div>
                  <div class="draft-content">
                    <input
                      class="title-input"
                      v-model="draft.problem.title"
                      :readonly="provider === 'demo'"
                      aria-label="题目标题"
                    /><textarea
                      v-model="draft.problem.statement"
                      :readonly="provider === 'demo'"
                      rows="7"
                      aria-label="题面"
                    ></textarea>
                    <div class="spec-badges">
                      <span
                        >输入
                        {{
                          ({ array: '整数数组', array_k: '数组和 K', string: '字符串' } as AnyData)[
                            draft.problem.input_kind
                          ]
                        }}</span
                      ><span>n ≤ {{ draft.problem.max_n }}</span
                      ><span>目标 {{ draft.problem.target_complexity }}</span>
                    </div>
                    <details v-if="provider === 'live'" class="advanced">
                      <summary>修改数据范围</summary>
                      <div class="two-fields">
                        <div>
                          <label class="field-label">最小 n</label
                          ><input type="number" v-model.number="draft.problem.min_n" />
                        </div>
                        <div>
                          <label class="field-label">最大 n</label
                          ><input type="number" v-model.number="draft.problem.max_n" />
                        </div>
                      </div>
                      <div class="two-fields" v-if="draft.problem.input_kind !== 'string'">
                        <div>
                          <label class="field-label">元素最小值</label
                          ><input type="number" v-model.number="draft.problem.min_value" />
                        </div>
                        <div>
                          <label class="field-label">元素最大值</label
                          ><input type="number" v-model.number="draft.problem.max_value" />
                        </div>
                      </div>
                      <div class="two-fields" v-if="draft.problem.input_kind === 'array_k'">
                        <div>
                          <label class="field-label">K 最小值</label
                          ><input type="number" v-model.number="draft.problem.k_min" />
                        </div>
                        <div>
                          <label class="field-label">K 最大值</label
                          ><input type="number" v-model.number="draft.problem.k_max" />
                        </div>
                      </div>
                      <template v-if="draft.problem.input_kind === 'string'"
                        ><label class="field-label">字符集</label><input v-model="draft.problem.alphabet"
                      /></template>
                    </details>
                    <div class="example-title">样例</div>
                    <div v-for="(ex, i) in draft.problem.examples" :key="i" class="example-grid">
                      <div>
                        <small>输入</small
                        ><textarea v-model="ex.input" :readonly="provider === 'demo'" rows="3" />
                      </div>
                      <div>
                        <small>输出</small
                        ><textarea v-model="ex.output" :readonly="provider === 'demo'" rows="3" />
                      </div>
                    </div>
                    <div v-if="provider === 'live'" class="rule-options">
                      <label class="check-label"
                        ><input type="checkbox" v-model="liveRules" />启用变形测试</label
                      >
                      <template v-if="liveRules">
                        <select v-model="relationChoice" aria-label="变形规则">
                          <option value="auto">由 Tester 根据题意推荐</option>
                          <option v-for="(name, key) in templates[draft.problem.input_kind]" :key="key" :value="key">{{ name }}</option>
                        </select>
                        <p>先用枚举法核对样例和变换前后的答案。没有合适的规则时，只做常规测试和复检。</p>
                      </template>
                    </div>
                    <div v-if="!draft.problem.supported" class="alert error-alert">
                      目前支持数组、数组加 K 和字符串题。
                    </div>
                    <details
                      v-if="provider === 'live' && draft.problem.review_notes.length"
                      class="advanced"
                    >
                      <summary>题面备注</summary>
                      <p v-for="note in draft.problem.review_notes">{{ note }}</p>
                    </details>
                  </div>
                  <div class="draft-action">
                    <button class="secondary-button" @click="draft = null">返回</button
                    ><button
                      class="primary-button"
                      :disabled="busy || (provider === 'live' && !liveReady) || !draft.problem.supported"
                      @click="start"
                    >
                      <Play :size="16" />开始测试
                    </button>
                  </div>
                </section>
              </div>
            </template>

            <template v-else>
              <div class="run-heading">
                <div>
                  <div class="run-title">
                    <h1>{{ job.title }}</h1>
                    <strong class="verdict" :class="job.status">
                      <LoaderCircle v-if="running" class="spin" :size="15" />
                      <CircleCheck v-else-if="job.status === 'passed'" :size="15" />
                      <CircleAlert v-else :size="15" />{{ job.status === 'passed' && metrics.repair_rounds ? '修复后测试通过' : stateText(job.status) }}
                    </strong>
                  </div>
                  <p>
                    <span class="mono">#{{ job.id.slice(0, 8) }}</span>
                    <span>{{ modelLabel(job) }}</span><span
                      >种子 {{ job.seed ?? '—' }}</span
                    ><span
                      >策略
                      {{
                        ({ shrink: '双解＋缩减', dual: '独立双解', single: '单 Agent 自查' } as AnyData)[
                          job.strategy
                        ]
                      }}</span
                    >
                    <span v-if="metrics.seconds"><Clock3 :size="13" /> {{ metrics.seconds }} 秒</span>
                    <span v-if="job.repairs.length">{{ job.repairs.length }} 轮修复</span>
                  </p>
                </div>
                <div class="run-actions">
                  <button
                    v-if="!running && job.provider === 'live' && job.problem"
                    class="secondary-button"
                    @click="revise"
                    :disabled="pending"
                  >
                    <RefreshCw :size="15" />修订并复检</button
                  ><button v-if="!running" class="secondary-button" @click="newTask()">
                    <Plus :size="16" />新建任务</button
                  ><a v-if="!running" class="primary-button" :href="'/api/jobs/' + job.id + '/export'"
                    ><Download :size="16" />导出题包</a
                  ><span v-else class="running-badge" role="status"
                    ><LoaderCircle :size="16" class="spin" />{{ job.stage }}</span
                  >
                </div>
              </div>
              <div v-if="job.error" class="alert error-alert" role="alert">
                <CircleAlert :size="18" />{{ job.error }}
              </div>
              <div v-if="canResume" class="review-line">
                <span>保留原记录，沿用已完成的模型步骤，重新执行当前轮测试。</span>
                <button class="text-link" :disabled="pending" @click="resumeJob">
                  <Play :size="14" />继续运行
                </button>
              </div>
              <p v-if="job.resumed_from" class="muted-note">
                接续自
                <button class="text-link" @click="openJob(job.resumed_from)">#{{ job.resumed_from.slice(0, 8) }}</button>。
                <span v-if="job.resumed_rounds">沿用前 {{ job.resumed_rounds }} 轮修改。</span>
                耗时与调用量只统计本次续跑。
              </p>
              <div v-if="remaining.length" class="review-line">
                <strong>{{ remaining.length }} 个用例未通过</strong>
                <span v-if="job.request?.auto_repair === false">已关闭自动修复，保留原代码。</span>
                <span v-else-if="remaining.every((r: AnyData) => r.phase === '独立复检')">独立复检发现了新反例。</span>
                <span v-else-if="metrics.repair_rounds">已尝试修复 {{ metrics.repair_rounds }} 轮。</span>
                <button class="text-link" @click="showRemaining">查看失败用例 <ArrowUpRight :size="14" /></button>
              </div>
              <TestTimeline :key="job.id" :rows="job.tests" @inspect="inspect" />
              <div class="result-layout" :class="{ inProgress: running }">
                <section class="result-panel panel">
                  <div class="result-tabs" role="tablist" aria-label="验证结果">
                    <button
                      v-for="(t, i) in tabs"
                      :key="t.id"
                      role="tab"
                      :id="'tab-' + t.id"
                      :aria-controls="'panel-' + t.id"
                      :aria-selected="tab === t.id"
                      :tabindex="tab === t.id ? 0 : -1"
                      :class="{ active: tab === t.id }"
                      @click="tab = t.id"
                      @keydown="onTabKeydown($event, i)"
                    >
                      <component :is="t.icon" :size="16" />{{ t.name }}
                      <span v-if="tabCounts[t.id]" class="tab-count">{{ tabCounts[t.id] }}</span>
                    </button>
                  </div>
                  <div
                    v-if="tab === 'overview'"
                    id="panel-overview"
                    role="tabpanel"
                    aria-labelledby="tab-overview"
                    class="overview-content"
                  >
                    <RelationPanel v-if="overviewRelation && job.relation_count" :key="job.id" :job="job" />
                    <template v-if="failed"
                      ><div class="evidence-heading">
                        <div>
                          <h2>{{ evidenceTitle }}</h2>
                        </div>
                        <button class="text-link" @click="inspect(failed)">
                          查看详情 <ArrowUpRight :size="14" />
                        </button>
                      </div>
                      <div class="failure-grid">
                        <div class="failure-input">
                          <small
                            >{{ failed.category
                            }}<template v-if="failed.phase && failed.phase !== failed.category">
                              · {{ failed.phase }}</template
                            ></small
                          >
                          <pre>{{ failed.input.trim() || '（空字符串）' }}</pre>
                          <span>{{ failed.round ? '第 ' + failed.round + ' 轮修复后' : '首轮' }}</span>
                        </div>
                        <div class="output-stack" :class="{ conflict: failed.expected != null }">
                          <div>
                            <span>待检程序</span
                            ><strong :class="{ 'text-coral': failed.candidate.status !== 'ok' }">{{
                              failed.candidate.status === 'ok'
                                ? failed.candidate.stdout.trim() || '无输出'
                                : failed.candidate.status
                            }}</strong>
                          </div>
                          <div>
                            <span>参考程序</span
                            ><strong :class="{ 'text-coral': failed.reference.status !== 'ok' }">{{
                              failed.reference.status === 'ok'
                                ? failed.reference.stdout.trim() || '无输出'
                                : failed.reference.status
                            }}</strong>
                          </div>
                          <div v-if="failed.expected">
                            <span>题面期望</span><strong>{{ failed.expected }}</strong>
                          </div>
                        </div>
                      </div>
                      <div v-if="job.diagnosis && failed.phase !== '独立复检'" class="diagnosis-card">
                        <div>
                          <small v-if="job.provider === 'live'">诊断结果</small>
                          <h3>{{ job.diagnosis.summary }}</h3>
                          <p v-if="job.provider === 'live'">{{ job.diagnosis.evidence }}</p>
                          <button v-if="lastRepair" class="text-link" @click="repairIndex = -1; tab = 'diff'">
                            查看代码改动 <ArrowUpRight :size="14" />
                          </button>
                        </div>
                      </div>
                      <div v-if="viewedStep" class="shrink-section">
                        <div class="example-title">
                          <span><GitBranch :size="16" />反例缩减</span>
                          <span>尝试 {{ job.shrink_attempts ?? shrinks.at(-1)?.attempt }} 次</span>
                        </div>
                        <div class="shrink-steps" role="group" aria-label="查看缩减过程中的输入">
                          <template v-for="(s, i) in shrinks" :key="i">
                            <ArrowRight v-if="i" :size="14" />
                            <button :aria-pressed="s === viewedStep" @click="shrinkStep = i">
                              <span
                                class="shrink-bar"
                                :style="{
                                  width:
                                    Math.max(
                                      18,
                                      Math.round((s.size / Math.max(1, shrinks[0]?.size || 1)) * 100),
                                    ) + '%',
                                }"
                              ></span>
                              <strong>{{ s.size }}</strong><small>{{
                                i ? '第 ' + i + ' 步' : '原输入'
                              }}</small>
                            </button>
                          </template>
                        </div>
                        <div class="step-data">
                          <small>输入 · 长度 {{ viewedStep.size }}</small>
                          <pre>{{ viewedStep.input.trim() || '（空字符串）' }}</pre>
                        </div>
                      </div>
                    </template>
                    <div v-else class="verification-empty">
                      <div class="orbit-icon">
                        <LoaderCircle v-if="running" class="spin" :size="34" /><ShieldCheck
                          v-else
                          :size="36"
                        />
                      </div>
                      <h2>{{ noEvidenceTitle }}</h2>
                      <div class="testing-tiles">
                        <span
                          v-for="item in [...new Set((job.tests || []).map((r: AnyData) => r.category))]"
                          >{{ item }}</span
                        >
                      </div>
                    </div>
                    <RelationPanel
                      v-if="!overviewRelation && job.relation_count != null"
                      :key="job.id"
                      :job="job"
                    />
                    <PerformancePanel v-if="metrics.performance" :result="metrics.performance" />
                    <p v-else-if="job.request?.performance && job.status === 'needs_review'" class="muted-note">
                      正确性测试尚未通过，已跳过规模测试。
                    </p>
                    <p v-if="job.status === 'needs_review' && !unresolved" class="muted-note">
                      {{ job.verdict }}
                    </p>
                    <details v-if="job.problem" class="run-details">
                      <summary>题面和运行详情</summary>
                      <p v-if="job.model_roles">
                        初始代码 {{ job.request?.candidate?.trim() ? '输入的已有程序' : job.model_roles.solver }} · 参考解 {{ job.model_roles.reference }} ·
                        诊断 {{ job.model_roles.critic }} · 修复 {{ job.model_roles.repair }}
                      </p>
                      <p>{{ job.problem.statement }}</p>
                      <p>
                        正确性测试执行程序 {{ metrics.executions ?? '—' }} 次，定向用例
                        {{
                          job.tests.filter((r: AnyData) => r.category === '定向测试' && r.phase === '验证')
                            .length
                        }}
                        个。
                      </p>
                      <p v-if="job.provider === 'live' && job.plan?.rationale">
                        测试计划 · {{ job.plan.rationale }}
                      </p>
                      <p v-if="job.provider === 'live' && metrics.llm">
                        验证阶段调用 {{ metrics.llm.calls }} 次模型，{{
                          metrics.llm.reported_calls
                        }}
                        次返回用量，共报告
                        {{ metrics.llm.input_tokens + metrics.llm.output_tokens }} tokens。
                      </p>
                      <p v-if="job.provider === 'live' && metrics.validation_seconds != null">
                        {{ job.resumed_from ? '继续运行后' : '题面确认后' }}，正确性验证共 {{ metrics.validation_seconds }} 秒，其中模型请求
                        {{ Number(metrics.llm.seconds).toFixed(2) }} 秒，Docker 批次
                        {{ metrics.batch_seconds }} 秒（含子进程 {{ metrics.process_seconds }} 秒）。
                        <template v-if="metrics.performance_seconds != null">另用 {{ metrics.performance_seconds }} 秒完成规模测试。</template>
                      </p>
                    </details>
                  </div>
                  <div
                    v-if="tab === 'code'"
                    id="panel-code"
                    role="tabpanel"
                    aria-labelledby="tab-code"
                    class="code-content"
                  >
                    <div class="segmented compact">
                      <button
                        :class="{ active: codeTab === 'candidate' }"
                        :aria-pressed="codeTab === 'candidate'"
                        @click="codeTab = 'candidate'"
                      >
                        待检程序</button
                      ><button
                        :class="{ active: codeTab === 'reference' }"
                        :aria-pressed="codeTab === 'reference'"
                        @click="codeTab = 'reference'"
                      >
                        独立参考解</button
                      ><button
                        :class="{ active: codeTab === 'original_candidate' }"
                        :aria-pressed="codeTab === 'original_candidate'"
                        @click="codeTab = 'original_candidate'"
                      >
                        原始版本
                      </button>
                    </div>
                    <CodeBlock v-if="job[codeTab] || running" :key="codeTab" :code="job[codeTab]" :label="codeTab + '.py'" />
                    <p v-else class="empty-text">任务已结束，没有生成这份代码。</p>
                  </div>
                  <div
                    v-if="tab === 'tests'"
                    id="panel-tests"
                    role="tabpanel"
                    aria-labelledby="tab-tests"
                    class="tests-content"
                  >
                    <div class="tests-toolbar">
                      <strong
                        >测试用例
                        <span
                          >{{ testQuery || testFilter !== 'all' ? tests.length + ' / ' : ''
                          }}{{ testTotal }}</span
                        ></strong
                      >
                      <div class="filter-group">
                        <div class="search-box">
                          <Search :size="15" />
                          <input
                            v-model="testQuery"
                            type="search"
                            placeholder="搜索类别、输入或输出"
                            aria-label="搜索测试用例"
                          />
                        </div>
                      </div>
                    </div>
                    <div class="filter-chips" role="group" aria-label="用例筛选">
                      <button v-if="remaining.length" :class="{ active: testFilter === 'remaining' }"
                        :aria-pressed="testFilter === 'remaining'" @click="testFilter = 'remaining'">
                        仍未通过 · {{ remaining.length }}
                      </button>
                      <button
                        v-for="f in testFilters"
                        :key="f.id"
                        :class="{ active: testFilter === f.id }"
                        :aria-pressed="testFilter === f.id"
                        @click="testFilter = f.id"
                      >
                        {{ f.name }}
                      </button>
                    </div>
                    <div class="test-table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th scope="col">状态</th>
                            <th scope="col">测试类别</th>
                            <th scope="col">阶段 / 轮次</th>
                            <th scope="col">待检 / 参考</th>
                            <th scope="col"><span class="visually-hidden">详情</span></th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr
                            v-for="(r, i) in tests"
                            :key="i"
                            tabindex="0"
                            @click="inspect(r)"
                            @keydown.enter.prevent="inspect(r)"
                            @keydown.space.prevent="inspect(r)"
                          >
                            <td>
                              <span class="test-state" :class="{ pass: r.passed }"
                                ><Check v-if="r.passed" :size="13" /><X v-else :size="13" />{{
                                  r.passed ? '通过' : '异常'
                                }}</span
                              >
                            </td>
                            <td>{{ r.category }}</td>
                            <td>{{ r.phase === '独立复检' ? r.phase : r.round ? '第 ' + r.round + ' 轮修复后' : '首轮测试' }}</td>
                            <td class="mono output-cell">
                              {{
                                r.candidate.status === 'ok' ? r.candidate.stdout.trim() : r.candidate.status
                              }}
                              /
                              {{
                                r.reference.status === 'ok' ? r.reference.stdout.trim() : r.reference.status
                              }}
                            </td>
                            <td><ArrowUpRight :size="14" /></td>
                          </tr>
                        </tbody>
                      </table>
                      <p v-if="!tests.length" class="empty-text">
                        {{ testTotal ? '没有匹配的用例' : '还没有测试记录' }}
                      </p>
                    </div>
                    <p v-if="tests.length" class="table-hint">点击任意一行查看输入与双方输出。</p>
                  </div>
                  <div
                    v-if="tab === 'diff'"
                    id="panel-diff"
                    role="tabpanel"
                    aria-labelledby="tab-diff"
                    class="diff-content"
                  >
                    <template v-if="lastRepair"
                      ><div class="diff-intro">
                        <select
                          v-if="job.repairs.length > 1"
                          v-model.number="repairIndex"
                          aria-label="查看修复轮次"
                        >
                          <option :value="-1">最近一轮</option>
                          <option v-for="(repair, i) in job.repairs" :value="i">
                            第 {{ repair.round }} 轮
                          </option></select
                        ><span class="small-tag">第 {{ lastRepair.round }} 轮修复</span
                        ><span
                          >修改对象：{{ lastRepair.target === 'candidate' ? '待检程序' : '参考程序' }}</span
                        >
                      </div>
                      <p v-if="lastRepair.diagnosis" class="muted-note">
                        修改原因 · {{ lastRepair.diagnosis.summary }}
                      </p>
                      <CodeBlock
                        :code="lastRepair.diff || '# 本轮代码没有变化'"
                        label="before.py → after.py"
                        diff
                      />
                    </template>
                    <div v-else class="verification-empty">
                      <GitCompareArrows :size="34" />
                      <h2>没有代码改动</h2>
                    </div>
                  </div>
                </section>
                <aside class="run-side">
                  <AgentFlow :key="job.id" :job="job" @progress="logLimit = $event" />
                  <section class="panel log-panel">
                    <h2>
                      <span
                        >运行日志 <small>{{ reversedEvents.length }} 条</small></span
                      >
                      <select v-model="logAgent" aria-label="按角色筛选运行日志">
                        <option value="">全部角色</option>
                        <option v-for="(name, id) in agentNames" :key="id" :value="id">
                          {{ name }} · {{ statusNames[agentStates[id]] || '无记录' }}
                        </option>
                      </select>
                    </h2>
                    <div class="event-list">
                      <div
                        v-for="event in reversedEvents"
                        :key="event.id"
                        class="event-item"
                        :class="event.status"
                      >
                        <i></i>
                        <div>
                          <small
                            >{{ agentName(event.agent) }}
                            <span>{{
                              new Date(event.at).toLocaleTimeString('zh-CN', { hour12: false })
                            }}</span></small
                          >
                          <p>{{ event.message }}</p>
                        </div>
                      </div>
                      <div v-if="!reversedEvents.length" class="event-empty">
                        {{ logAgent ? '当前进度下暂无该角色的日志' : '等待任务启动…' }}
                      </div>
                    </div>
                  </section>
                </aside>
              </div>
            </template>
          </template>

          <template v-if="page === 'history'"
            ><div class="page-heading">
              <div>
                <div class="eyebrow"><i></i>EXECUTION ARCHIVE</div>
                <h1>运行记录</h1>
                <p class="page-sub">每次验证的题目、策略与复检结果，点击任意一行可回到该次运行。</p>
              </div>
              <button class="secondary-button" @click="refreshHistory"><RefreshCw :size="16" />刷新</button>
            </div>
            <div v-if="history.length" class="history-stats">
              <div class="stat-tile">
                <div>
                  <small>近期任务（最多 50 条）</small>
                  <strong>{{ history.length }}</strong>
                </div>
                <span class="stat-icon"><History :size="19" /></span>
              </div>
              <div class="stat-tile">
                <div>
                  <small>已完成任务通过率</small>
                  <strong>{{ historyPassRate }}</strong>
                </div>
                <span class="stat-icon"><ShieldCheck :size="19" /></span>
              </div>
              <div class="stat-tile">
                <div>
                  <small>真实模型运行</small>
                  <strong>{{ historyLiveCount }}</strong>
                </div>
                <span class="stat-icon"><Activity :size="19" /></span>
              </div>
            </div>
            <section class="panel history-panel">
              <div v-if="!history.length" class="verification-empty">
                <History :size="36" />
                <h2>还没有运行记录</h2>
                <button class="primary-button" @click="newTask()">创建任务<ArrowRight :size="16" /></button>
              </div>
              <template v-else>
                <div class="history-filters">
                  <div class="search-box">
                    <Search :size="16" />
                    <input
                      v-model="historyQuery"
                      type="search"
                      placeholder="搜索题目或任务编号"
                      aria-label="搜索运行记录"
                    />
                  </div>
                  <select v-model="historyStatus" aria-label="按状态筛选">
                    <option value="all">全部状态</option>
                    <option value="passed">测试通过</option>
                    <option v-for="status in ['needs_review', 'running', 'queued', 'error', 'interrupted']"
                      :key="status" :value="status">{{ stateText(status) }}</option>
                  </select>
                  <select v-model="historyProvider" aria-label="按来源筛选">
                    <option value="all">全部来源</option>
                    <option value="demo">内置演示</option>
                    <option value="live">真实模型</option>
                  </select>
                  <span class="history-count">{{ historyFiltered.length }} / {{ history.length }} 条</span>
                </div>
                <table v-if="historyFiltered.length">
                  <thead>
                    <tr>
                      <th scope="col">题目 / 时间</th>
                      <th scope="col">来源 / 策略</th>
                      <th scope="col">状态</th>
                      <th scope="col">独立复检</th>
                      <th scope="col">耗时</th>
                      <th scope="col"><span class="visually-hidden">打开</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="r in historyFiltered"
                      :key="r.id"
                      tabindex="0"
                      @click="openJob(r.id)"
                      @keydown.enter.prevent="openJob(r.id)"
                      @keydown.space.prevent="openJob(r.id)"
                    >
                      <td>
                        <strong>{{ r.title }}</strong><small class="history-time"
                          >{{ timeText(r.created_at) }} · #{{ r.id.slice(0, 8) }}</small
                        >
                      </td>
                      <td>
                        {{ modelLabel(r)
                        }}<small class="history-time">{{
                          (
                            {
                              shrink: '对拍并缩减反例',
                              dual: '双解对拍',
                              single: '单 Agent 自查',
                            } as AnyData
                          )[r.strategy]
                        }}</small>
                      </td>
                      <td>
                        <span class="small-tag" :class="r.status === 'passed' ? '' : 'neutral'">{{
                          stateText(r.status)
                        }}</span>
                      </td>
                      <td class="mono">
                        {{ r.metrics?.holdout_passed ?? '—' }} / {{ r.metrics?.holdout_total ?? '—' }}
                      </td>
                      <td>{{ r.metrics?.seconds ?? '—' }} s</td>
                      <td><ArrowUpRight :size="17" /></td>
                    </tr>
                  </tbody>
                </table>
                <p v-else class="empty-text">没有匹配的运行记录</p>
              </template>
            </section>
          </template>

          <template v-if="page === 'guide'"
            ><div class="page-heading">
              <div>
                <div class="eyebrow"><i></i>SYSTEM OVERVIEW</div>
                <h1>使用说明</h1>
                <p class="page-sub">这个工具怎么找出代码里的错误，以及它能测哪些题。</p>
              </div>
            </div>
            <div class="guide-grid">
              <section class="panel guide-card">
                <span class="mode-icon mint"><GitBranch :size="24" /></span>
                <h2>怎么找出代码里的错误？</h2>
                <h3>对拍</h3>
                <p>用同一组数据分别跑待检程序和参考解，比较输出。遇到题目样例，还会核对给出的答案。</p>
                <h3>变形测试</h3>
                <p>
                  例如求最大连续子数组和，把数组反过来，答案应该一样。即使两份代码碰巧算出同一个错答案，这一步也有机会发现问题。
                </p>
                <h3>缩减反例</h3>
                <p>
                  如果两份代码的答案不同，就试着删掉几个元素，或者把数字改小，直到找到更容易看懂的例子。
                </p>
                <h3>修复和复检</h3>
                <p>每次修改后重跑原来的用例。最后再换一批新数据，单独记录成绩。</p>
              </section>
              <section class="panel guide-card">
                <span class="mode-icon lilac"><ShieldCheck :size="24" /></span>
                <h2>能测哪些题？</h2>
                <h3>输入和输出</h3>
                <p>
                  支持整数数组、带参数 K 的整数数组和字符串。Python 程序从标准输入读数据，输出一个整数。
                </p>
                <h3>内置演示</h3>
                <p>三道示例题用的是预先写好的程序和修复版本。测试在本地运行，不调用模型。</p>
                <h3>学校模型</h3>
                <p>可以生成新题，也可以检查你粘贴的题面和代码。程序在 Docker 中运行。</p>
                <h3>测试结果</h3>
                <p>参考解只跑小规模输入。打开“规模测试”后，正确性测试通过的待检程序还会跑到题目规定的最大规模。</p>
              </section>
            </div>
            <div class="guide-cta">
              <div>
                <h3>直接体验双解同源故障挑战</h3>
                <p>一键启动“配对题双解共同丢失负号”示例，观察变形测试如何发现普通对拍遗漏的漏洞。</p>
              </div>
              <button class="primary-button" :disabled="busy" @click="sharedChallenge">
                <Play :size="16" />运行变形测试示例<ArrowRight :size="16" />
              </button>
            </div></template
          >
        </template>
      </main>
    </div>

    <div v-if="settings" class="modal-backdrop" @click.self="settings = false">
      <section class="modal" role="dialog" aria-modal="true" aria-labelledby="settings-title">
        <div class="section-title">
          <span id="settings-title"><Settings2 :size="19" />环境配置</span
          ><button class="icon-button" data-autofocus @click="settings = false" aria-label="关闭配置">
            <X :size="20" />
          </button>
        </div>
        <div class="modal-body">
          <div class="config-status">
            <span>学校模型</span
            ><span class="small-tag" :class="{ neutral: !health.model_configured }">{{
              health.model_configured ? '已配置' : '待配置'
            }}</span>
          </div>
          <p>在项目根目录将 <code>.env.example</code> 复制为 <code>.env</code>，填写模型信息后重启服务。</p>
          <pre class="config-code">
LLM_BASE_URL=模型服务的接口地址
LLM_API_KEY=你的密钥
LLM_MODEL_ID=平台提供的模型名称</pre>
          <div class="config-status">
            <span>Docker 隔离执行</span
            ><span class="small-tag" :class="{ neutral: !health.docker?.ready }">{{
              health.docker?.message || '检查中'
            }}</span>
          </div>
          <p>启动 Docker Desktop 的 Linux 引擎，并准备执行镜像：</p>
          <pre class="config-code">docker pull python:3.13-slim</pre>
          <button class="secondary-button full" @click="refreshHealth">
            <RefreshCw :size="16" />重新检查环境
          </button>
        </div>
      </section>
    </div>
    <div v-if="selectedTest" class="modal-backdrop" @click.self="selectedTest = null">
      <section class="modal wide" role="dialog" aria-modal="true" aria-labelledby="test-modal-title">
        <div class="section-title">
          <span id="test-modal-title">测试用例 · {{ selectedTest.category }}</span
          ><button class="icon-button" data-autofocus @click="selectedTest = null" aria-label="关闭详情">
            <X :size="20" />
          </button>
        </div>
        <div class="modal-body">
          <RelationProof v-if="selectedTest.relation" :row="selectedTest" />
          <label class="field-label">{{ selectedTest.relation ? '变形输入' : '输入' }}</label>
          <pre class="config-code">{{ selectedTest.input }}</pre>
          <div class="two-fields">
            <div>
              <label class="field-label">待检程序 · {{ selectedTest.candidate.status }}</label>
              <pre class="config-code">{{
                (selectedTest.candidate.stdout + ' ' + selectedTest.candidate.stderr).trim() || '(无输出)'
              }}</pre>
              <small>{{ selectedTest.candidate.ms }} ms</small>
            </div>
            <div>
              <label class="field-label">参考程序 · {{ selectedTest.reference.status }}</label>
              <pre class="config-code">{{
                (selectedTest.reference.stdout + ' ' + selectedTest.reference.stderr).trim() || '(无输出)'
              }}</pre>
              <small>{{ selectedTest.reference.ms }} ms</small>
            </div>
          </div>
          <template v-if="selectedTest.expected"
            ><label class="field-label">题面期望输出</label>
            <pre class="config-code">{{ selectedTest.expected }}</pre>
          </template>
        </div>
      </section>
    </div>
  </div>
</template>

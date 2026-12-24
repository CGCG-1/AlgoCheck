<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  ArrowRight,
  ArrowUpRight,
  Activity,
  Beaker,
  Check,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Clock3,
  Code2,
  Download,
  FlaskConical,
  GitCompareArrows,
  GitBranch,
  LoaderCircle,
  Play,
  Plus,
  RefreshCw,
  ScanLine,
  Search,
  Settings2,
  ShieldCheck,
  FilePlus2,
  Cpu,
  X,
} from 'lucide-vue-next'
import AppDialog from './AppDialog.vue'
import EnvironmentPanel from './EnvironmentPanel.vue'
import DraftReview from './DraftReview.vue'
import WorkspaceNav from './WorkspaceNav.vue'
import RunHistory from './RunHistory.vue'
import GuidePage from './GuidePage.vue'
import PythonEditor from './PythonEditor.vue'
import CodeVersion from './CodeVersion.vue'
import CodeBlock from './CodeBlock.vue'
import StatementReference from './StatementReference.vue'
import type { Destination } from './agentResult'
import AgentFlow from './AgentFlow.vue'
import RelationPanel from './RelationPanel.vue'
import PerformancePanel from './PerformancePanel.vue'
import RelationProof from './RelationProof.vue'
import ExperimentCenter from './ExperimentCenter.vue'
import TestTimeline from './TestTimeline.vue'
import RunProgress from './RunProgress.vue'
import ElapsedTime from './ElapsedTime.vue'
import CaseEvidence from './CaseEvidence.vue'
import { testStage } from './testStage'
import { exampleFor, type Example } from './demoExamples'
import { noSolutionOutput, executionLabel } from './programOutput'
import TransformDemo from './TransformDemo.vue'

type AnyData = Record<string, any>

/* ───────────── 主题 ───────────── */
type Theme = 'light' | 'dark' | 'system'
const THEME_KEY = 'algocheck-theme'
const theme = ref<Theme>((localStorage.getItem(THEME_KEY) as Theme) || 'system')
const systemDark = window.matchMedia('(prefers-color-scheme: dark)')
function applyTheme() {
  const value = theme.value
  document.documentElement.dataset.theme =
    value === 'system' ? (systemDark.matches ? 'dark' : 'light') : value
}
applyTheme()
systemDark.addEventListener('change', applyTheme)
watch(theme, (value) => {
  localStorage.setItem(THEME_KEY, value)
  applyTheme()
})
const desktopEditor = window.matchMedia('(min-width: 931px)')
const wideEditor = ref(desktopEditor.matches)
function updateEditorLayout() {
  wideEditor.value = desktopEditor.matches
}
desktopEditor.addEventListener('change', updateEditorLayout)
const compact = ref(localStorage.getItem('algocheck-nav') === 'compact')
watch(compact, (on) => localStorage.setItem('algocheck-nav', on ? 'compact' : 'full'))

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
  draftStartedAt = ref(0),
  error = ref(''),
  tab = ref('overview'),
  codeTab = ref('candidate')
const metamorphic = ref(true),
  liveRules = ref(false),
  relationChoice = ref('auto'),
  measureScale = ref(false)
const autoRepair = ref(true),
  seed = ref(42),
  testCount = ref(60),
  strategy = ref('shrink')
const settings = ref(false),
  testFilter = ref('all'),
  testQuery = ref(''),
  selectedTest = ref<AnyData | null>(null)
const booting = ref(true)
const source = ref<EventSource | null>(null)
let poll: ReturnType<typeof setInterval> | undefined
let loadingJob = false
const busy = computed(() => pending.value || ['queued', 'running'].includes(job.value?.status))
const sideEditor = computed(
  () => wideEditor.value && provider.value === 'live' && mode.value === 'diagnose' && !draft.value,
)
const activePreset = computed(() => presets.value.find((p) => p.id === preset.value))
const profileReady = computed(
  () =>
    health.value.profiles?.find((p: AnyData) => p.id === modelProfile.value)?.ready ??
    health.value.model_configured,
)
const liveReady = computed(() => profileReady.value && health.value.docker?.ready)
const roles = computed(() => health.value.profiles?.find((p: AnyData) => p.id === modelProfile.value)?.models)
function modelLabel(record: AnyData) {
  if (record.provider === 'demo') return '内置演示'
  if (record.request?.candidate?.trim()) {
    return record.model_roles?.reference
      ? '已提交代码 · 参考解 ' + record.model_roles.reference
      : '已提交代码'
  }
  const profile = health.value.profiles?.find((p: AnyData) => p.id === record.model_profile)
  if (profile) return profile.label
  const { solver, reference } = record.model_roles || {}
  if (solver && reference && solver !== reference) return solver + ' · ' + reference
  return solver || (record.model_profile ? '在线模型' : '学校模型')
}
function strategyName(strategy: string) {
  return (
    ({ shrink: '对拍并缩减反例', dual: '双解对拍', single: '单 Agent 自查' } as Record<string, string>)[
      strategy
    ] || strategy
  )
}
const metrics = computed(() => job.value?.metrics || {})
const running = computed(() => ['queued', 'running'].includes(job.value?.status))
const activeTest = computed(() => {
  const current = job.value
  if (current && running.value && ['验证', '回归', '变形测试', '独立复检'].includes(current.stage))
    return testStage({ phase: current.stage, round: current.repairs.length })
})
const canResume = computed(
  () =>
    job.value?.provider === 'live' &&
    job.value.request &&
    ['error', 'interrupted'].includes(job.value.status),
)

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
const timelineFilter = ref<{ label: string; failedOnly: boolean }>()
function showStage(label: string, failedOnly: boolean) {
  if (label === '独立复检' && !failedOnly) return showTests('holdout')
  timelineFilter.value = { label, failedOnly }
  void showTests('stage')
}
async function showTests(filter: string) {
  testQuery.value = ''
  testFilter.value = filter
  tab.value = 'tests'
  await nextTick()
  document.querySelector('.test-table-wrap')?.scrollTo(0, 0)
  const target = document.getElementById('tab-tests')
  target?.focus({ preventScroll: true })
  if (
    target &&
    (target.getBoundingClientRect().top < 70 ||
      target.getBoundingClientRect().top > window.innerHeight * 0.48)
  )
    target.scrollIntoView({ block: 'center' })
}
const tests = computed(() => {
  const q = testQuery.value.trim().toLowerCase()
  return (job.value?.tests || []).filter((r: AnyData) => {
    if (testFilter.value === 'stage' && timelineFilter.value) {
      const { label, failedOnly } = timelineFilter.value
      if (testStage(r) !== label || (failedOnly && r.passed)) return false
    }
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

const repairIndex = ref(-1)
const lastRepair = computed(() => job.value?.repairs?.at(repairIndex.value))
const shrinks = computed<AnyData[]>(() => {
  const steps = job.value?.shrinks || []
  return steps.filter((s: AnyData) => s.round === failed.value?.round && failed.value?.phase !== '独立复检')
})
const liveTopic = ref(''),
  liveStatement = ref('')
function useTopic(value: string) {
  topic.value = value
  document.getElementById('topic')?.focus()
}
function useStatement(p: AnyData) {
  const sample = p.examples[0]
  const range = [`${p.min_n} ≤ n ≤ ${p.max_n}`]
  if (p.input_kind !== 'string') range.push(`${p.min_value} ≤ a[i] ≤ ${p.max_value}`)
  if (p.input_kind === 'array_k') range.push(`${p.k_min} ≤ K ≤ ${p.k_max}`)
  statement.value = [
    p.title, p.statement, '数据范围：' + range.join('，'),
    '样例输入', sample.input.trim(), '样例输出', sample.output.trim(),
  ].join('\n')
  document.getElementById('statement')?.focus()
}
const scaleHint = computed(() => {
  const limit = draft.value?.problem?.max_n ?? (mode.value === 'generate' ? scale.value : 0)
  if (!measureScale.value || !limit || limit > 10000 || limit < 1) return '复检后测耗时与峰值内存'
  const sizes = [100, 1000].filter(n => n < limit)
  return 'n = ' + [...sizes, limit].map(n => n.toLocaleString('en-US')).join(' → ')
})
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
  () => draft.value?.id,
  () => {
    liveRules.value = draft.value?.mode === 'generate'
  },
)
watch(
  () => [draft.value?.id, draft.value?.problem?.input_kind, draft.value?.problem?.statement],
  () => {
    relationChoice.value = 'auto'
  },
)
function navigate(section: string) {
  ++opened
  if (section === 'history') showHistory()
  else page.value = section
}
const locationKey = computed(() =>
  page.value !== 'workbench'
    ? '?page=' + page.value
    : job.value
      ? '?job=' + encodeURIComponent(job.value.id)
      : '',
)
watch(locationKey, (query) => {
  if (location.search !== query) window.history.pushState(null, '', location.pathname + query)
  window.scrollTo(0, 0)
})
async function readLocation() {
  closeModals()
  const params = new URLSearchParams(location.search)
  const id = params.get('job')
  const section = params.get('page')
  if (section && ['experiments', 'history', 'guide'].includes(section)) navigate(section)
  else if (id) await openJob(id)
  else {
    source.value?.close()
    ++opened
    job.value = null
    page.value = 'workbench'
  }
}
watch([page, () => job.value?.title], () => {
  const titles: Record<string, string> = { experiments: '实验中心', history: '运行记录', guide: '项目说明' }
  document.title = (titles[page.value] || job.value?.title || '验证工作台') + ' · AlgoCheck'
})

watch(
  () => job.value?.id,
  () => {
    logLimit.value = null
    logAgent.value = ''
    testQuery.value = ''
    timelineFilter.value = undefined
    testFilter.value = 'all'
  },
)

const logLimit = ref<number | null>(null)
const logAgent = ref('')
const logList = ref<HTMLElement>()
async function showLogs(id: string) {
  logAgent.value = id
  await nextTick()
  if (!logList.value) return
  logList.value.scrollTop = 0
  logList.value.focus({ preventScroll: true })
  logList.value.scrollIntoView({ block: 'nearest' })
}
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

const versions = ref<Record<string, string>>({ pairs: 'shared', subarray: 'bad', unique: 'bad' })
const pairBug = ref('shared')
const codeVariant = computed({
  get: () => versions.value[preset.value],
  set: (v: string) => {
    versions.value[preset.value] = v
    if (preset.value === 'pairs' && v !== 'good') pairBug.value = v
  },
})
const exampleRun = ref<{ id: string; example: Example }>()
const preferredExample = computed(() =>
  exampleRun.value?.id === job.value?.id ? exampleRun.value?.example : undefined,
)
const bugNames: Record<string, string> = {
  pairs: '漏掉等号',
  unique: '窗口左边界回退',
  subarray: '允许选择空数组',
}
const overviewRelation = computed(
  () => preferredExample.value || failed.value?.relation || job.value?.repairs?.[0]?.evidence?.relation,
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
watch(error, async (message) => {
  if (!message) return
  await nextTick()
  document.querySelector<HTMLElement>('main > .error-alert')?.scrollIntoView({ block: 'nearest' })
})
const checking = ref(false)
async function refreshHealth() {
  checking.value = true
  try {
    health.value = await api('/health')
    if (error.value.startsWith('无法连接后端')) error.value = ''
  } catch {
    health.value = {}
    error.value = '无法连接后端，请确认本地服务已启动'
  } finally {
    checking.value = false
  }
}
function showHistory() {
  page.value = 'history'
  void refreshHistory()
}
async function refreshHistory() {
  try {
    history.value = await api('/jobs')
  } catch (e: any) {
    error.value = e.message
  }
}
function newTask() {
  if (busy.value) return
  source.value?.close()
  ++opened
  job.value = null
  draft.value = null
  page.value = 'workbench'
  tab.value = 'overview'
  error.value = ''
  candidate.value = ''
  window.scrollTo(0, 0)
}
async function openFromGuide(nextMode: string) {
  if (busy.value) return
  if (job.value) newTask()
  page.value = 'workbench'
  mode.value = nextMode
  changeProvider('live')
  await nextTick()
  const target = draft.value ? '.draft-panel' : nextMode === 'generate' ? '#topic' : '#statement'
  document.querySelector<HTMLElement>(target)?.focus({ preventScroll: true })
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
  if (next === 'live' && !profileReady.value)
    modelProfile.value = health.value.profiles?.find((p: AnyData) => p.ready)?.id || modelProfile.value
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
async function dismissDraft() {
  draft.value = null
  error.value = ''
  await nextTick()
  document.querySelector<HTMLElement>('.setup-panel button[type=submit]')?.focus({ preventScroll: true })
  window.scrollTo(0, 0)
}
function draftRequest() {
  return {
    mode: mode.value,
    provider: provider.value,
    model_profile: modelProfile.value,
    preset: preset.value,
    topic: mode.value === 'generate' ? topic.value : '',
    difficulty: difficulty.value,
    scale: mode.value === 'generate' ? scale.value : 100,
    statement: mode.value === 'diagnose' ? statement.value : '',
  }
}
function testOptions() {
  return {
    candidate: mode.value === 'diagnose' && provider.value === 'live' ? candidate.value : '',
    inject_fault: provider.value === 'demo' && codeVariant.value !== 'good',
    shared_fault: provider.value === 'demo' && codeVariant.value === 'shared',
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
  }
}
async function createDraft() {
  if (busy.value || draft.value || (provider.value === 'live' && !profileReady.value)) return
  draftStartedAt.value = Date.now()
  pending.value = true
  error.value = ''
  draft.value = null
  const token = ++generation
  try {
    const result = await api('/drafts', {
      method: 'POST',
      body: JSON.stringify(draftRequest()),
    })
    if (token === generation) {
      draft.value = result
      await nextTick()
      if (page.value === 'workbench') {
        document.querySelector<HTMLElement>('.draft-panel')?.focus({ preventScroll: true })
        window.scrollTo(0, 0)
      }
    } else error.value = '设置已更改，请重新生成题面。'
  } catch (e: any) {
    error.value = e.message
  } finally {
    pending.value = false
  }
}
async function start() {
  if (!draft.value || busy.value || (provider.value === 'live' && !liveReady.value)) return
  if (!document.querySelector<HTMLFormElement>('.setup-panel')?.reportValidity()) return
  pending.value = true
  error.value = ''
  try {
    const example =
      provider.value === 'demo' && metamorphic.value ? exampleFor(preset.value, pairBug.value) : undefined
    const r = await api('/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...testOptions(), draft_id: draft.value.id, problem: draft.value.problem }),
    })
    draft.value = null
    tab.value = 'overview'
    if (example) exampleRun.value = { id: r.id, example }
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
    measureScale.value = previous.request?.performance ?? false
    modelProfile.value = next.model_profile || 'school'
    draft.value = next
    await nextTick()
    const relation = previous.request?.relation_profile
    liveRules.value = !!relation && relation !== 'off'
    relationChoice.value = liveRules.value ? relation : 'auto'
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
  let data: AnyData
  try {
    data = await api('/jobs/' + encodeURIComponent(id))
  } catch (e: any) {
    if (token === opened) error.value = e.message
    return
  }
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
  window.scrollTo(0, 0)
  if (['queued', 'running'].includes(job.value!.status)) {
    void refreshHistory()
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
const noSolution = computed(() => noSolutionOutput(job.value?.problem?.statement ?? ''))
function resultLabel(run: AnyData) {
  if (run.status !== 'ok') return executionLabel(run.status)
  return run.stdout.trim() === noSolution.value ? '无解' : '正常输出'
}
function inspect(row: AnyData) {
  selectedTest.value = row
}
async function runExample(fromWorkspace = false) {
  if (busy.value) return
  if (fromWorkspace && !document.querySelector<HTMLFormElement>('.setup-panel')?.reportValidity()) return
  const request = fromWorkspace ? draftRequest() : { provider: 'demo', mode: 'diagnose', preset: 'pairs' }
  const example = exampleFor(request.preset, fromWorkspace ? pairBug.value : 'shared')
  const options = fromWorkspace
    ? testOptions()
    : { inject_fault: true, shared_fault: true, test_count: 16, seed: 42, strategy: 'shrink' }
  pending.value = true
  error.value = ''
  try {
    const demo = await api('/drafts', { method: 'POST', body: JSON.stringify(request) })
    const run = await api('/jobs', {
      method: 'POST',
      body: JSON.stringify({ ...options, draft_id: demo.id, problem: demo.problem }),
    })
    exampleRun.value = { id: run.id, example }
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
async function openAgentResult(target: Destination) {
  if (target === 'relations' || target === 'tests') return showTests(target === 'tests' ? 'all' : 'relations')
  if (target === 'diff') return showLastRepair()
  if (target === 'problem') {
    tab.value = 'overview'
    await nextTick()
    const details = document.querySelector<HTMLDetailsElement>('.run-details')
    if (details) {
      details.open = true
      details.querySelector('summary')?.focus({ preventScroll: true })
      details.scrollIntoView({ block: 'center' })
    }
    return
  }
  codeTab.value = target
  tab.value = 'code'
  await nextTick()
  document.getElementById('tab-code')?.focus()
}
async function showLastRepair() {
  repairIndex.value = -1
  tab.value = 'diff'
  await nextTick()
  document.getElementById('tab-diff')?.focus()
}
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
onMounted(async () => {
  try {
    void refreshHealth()
    await Promise.all([
      refreshHistory(),
      api('/presets').then((r) => {
        presets.value = r
        if (provider.value === 'demo') choosePreset()
      }),
    ])
    await readLocation()
    window.addEventListener('popstate', readLocation)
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
  desktopEditor.removeEventListener('change', updateEditorLayout)
  systemDark.removeEventListener('change', applyTheme)
  window.removeEventListener('popstate', readLocation)
  source.value?.close()
  if (poll) clearInterval(poll)
})
</script>

<template>
  <div class="app-shell" :class="{ compact }">
    <div class="main-shell">
      <WorkspaceNav
        v-model:theme="theme"
        :page="page"
        :collapsed="compact"
        :checking="checking"
        :history="history"
        :health="health"
        :job="job"
        :pending="pending"
        :time-text="timeText"
        :state-text="stateText"
        @navigate="navigate"
        @open="openJob"
        @settings="settings = true"
        @collapse="compact = !compact"
      />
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
          <ExperimentCenter v-if="page === 'experiments'" :api="api" :busy="busy" @challenge="runExample()" />
          <template v-if="page === 'workbench'">
            <template v-if="!job">
              <div class="page-heading task-heading">
                <div>
                  <h1>新建任务</h1>
                  <p class="page-sub">
                    {{
                      draft
                        ? provider === 'demo'
                          ? '核对题目和样例，准备好后开始测试。'
                          : '可以直接修改题面、数据范围和样例。'
                        : provider === 'demo'
                          ? mode === 'generate'
                            ? '先试一道示例题，或切换到在线模型，按知识点出题。'
                            : '用示例程序查看诊断过程，或切换到在线模型，提交自己的题目。'
                          : mode === 'generate'
                            ? '从知识点生成算法题，确认题面后验证解法。'
                            : '粘贴题面，可附上 Python 代码。代码留空时由 Solver 编写。'
                    }}
                  </p>
                </div>
                <ol class="steps" aria-label="验证步骤">
                  <li :class="{ done: draft }" :aria-current="!draft ? 'step' : undefined">
                    <span><Check v-if="draft" :size="14" /><template v-else>1</template></span
                    >配置任务
                  </li>
                  <li :aria-current="draft ? 'step' : undefined"><span>2</span>确认题目</li>
                  <li><span>3</span>查看结果</li>
                </ol>
              </div>
              <div
                class="setup-grid"
                :class="{ examples: provider === 'demo' && !draft && mode === 'generate' }"
              >
                <form class="panel setup-panel" @submit.prevent="createDraft" :aria-busy="pending">
                  <fieldset :disabled="pending">
                    <div class="task-modes" role="group" aria-label="任务类型">
                      <button type="button" :aria-pressed="mode === 'generate'" @click="mode = 'generate'">
                        <FilePlus2 :size="17" />自动出题
                      </button>
                      <button type="button" :aria-pressed="mode === 'diagnose'" @click="mode = 'diagnose'">
                        <ScanLine :size="17" />检查已有题目
                      </button>
                    </div>
                    <div class="field-label" id="provider-label">
                      运行方式<span v-if="provider === 'demo'">内置演示不调用模型</span>
                    </div>
                    <div class="segmented" role="group" aria-labelledby="provider-label">
                      <button
                        type="button"
                        :class="{ active: provider === 'demo' }"
                        :aria-pressed="provider === 'demo'"
                        @click="changeProvider('demo')"
                      >
                        <Beaker :size="15" />内置演示</button
                      ><button
                        type="button"
                        :class="{ active: provider === 'live' }"
                        :aria-pressed="provider === 'live'"
                        @click="changeProvider('live')"
                      >
                        <Cpu :size="16" />在线模型
                      </button>
                    </div>
                    <template v-if="provider === 'live'">
                      <label class="field-label" for="model-profile">模型分工</label>
                      <select id="model-profile" v-model="modelProfile">
                        <option v-if="!health.profiles" value="school">学校模型</option>
                        <option v-for="p in health.profiles" :key="p.id" :value="p.id" :disabled="!p.ready">
                          {{ p.label }}
                        </option>
                      </select>
                    </template>
                    <div class="source-note warning" v-if="provider === 'live' && health.ok && !liveReady">
                      <CircleAlert :size="15" />
                      <span
                        >{{ !profileReady ? '所选模型还没配置。' : '启动 Docker 后就能运行代码。' }}
                        <button type="button" class="text-link" @click="settings = true">查看设置</button>
                      </span>
                    </div>
                    <template v-if="provider === 'demo'"
                      ><label class="field-label" for="preset">示例题</label
                      ><select id="preset" v-model="preset" @change="choosePreset">
                        <option v-for="p in presets" :value="p.id">{{ p.title }} · {{ p.topic }}</option>
                      </select></template
                    >
                    <template v-if="mode === 'generate'"
                      ><template v-if="provider === 'live'">
                        <label class="field-label" for="topic">知识点</label>
                        <input
                          id="topic"
                          required
                          pattern=".*\S.*"
                          maxlength="500"
                          v-model="topic"
                          placeholder="例如前缀和、双指针、动态规划"
                        />
                      </template>
                      <div class="two-fields" :class="{ 'sample-fields': provider === 'demo' }">
                        <div v-if="provider === 'live'">
                          <label class="field-label" for="level">难度</label>
                          <select id="level" v-model="difficulty">
                            <option>入门</option>
                            <option>中等</option>
                            <option>进阶</option>
                          </select>
                        </div>
                        <div>
                          <label class="field-label" for="scale">最大规模 n</label
                          ><input
                            id="scale"
                            required
                            v-model.number="scale"
                            type="number"
                            min="10"
                            max="10000"
                          />
                        </div>
                        <div v-if="provider === 'demo'">
                          <CodeVersion v-model="codeVariant" :preset="preset" :bug="bugNames[preset]" />
                        </div></div
                    ></template>
                    <template v-else-if="provider === 'live'"
                      ><div class="field-label">
                        <label for="statement">题面</label>
                        <button v-if="!statement.trim() && activePreset" type="button" class="text-link fill-statement" @click="useStatement(activePreset.problem)">
                          填入示例题面
                        </button>
                      </div
                      ><textarea
                        id="statement"
                        required
                        minlength="10"
                        maxlength="18000"
                        v-model="statement"
                        :rows="sideEditor ? 6 : 5"
                        placeholder="输入题意、输入输出格式、范围及样例…"
                      ></textarea>
                      <PythonEditor
                        v-if="!sideEditor"
                        v-model="candidate"
                        :statement="statement"
                        :disabled="pending"
                      />
                    </template>
                    <div v-else class="sample-diagnose">
                      <details class="sample-text">
                        <summary>查看示例题面</summary>
                        <p>{{ statement }}</p>
                      </details>
                      <CodeVersion v-model="codeVariant" :preset="preset" :bug="bugNames[preset]" />
                    </div>
                    <div class="run-options">
                      <label v-if="provider === 'demo'">
                        <input type="checkbox" role="switch" v-model="metamorphic" />
                        <span>变形测试</span><small>检查输入变换前后的输出规律</small>
                      </label>
                      <label v-if="strategy !== 'single'">
                        <input type="checkbox" role="switch" v-model="autoRepair" />
                        <span>自动修复</span><small>发现错误后最多修复 2 轮</small>
                      </label>
                      <label v-if="provider === 'live'">
                        <input type="checkbox" role="switch" v-model="measureScale" />
                        <span>规模测试</span><small>{{ scaleHint }}</small>
                      </label>
                    </div>
                    <details class="advanced">
                      <summary>
                        <Settings2 :size="15" />更多设置 <small>{{ strategyName(strategy) }}</small
                        ><ChevronRight :size="14" />
                      </summary>

                      <div class="two-fields">
                        <div>
                          <label class="field-label" for="seed">随机种子</label
                          ><input
                            id="seed"
                            required
                            v-model.number="seed"
                            type="number"
                            min="0"
                            max="2147483647"
                          />
                        </div>
                        <div>
                          <label class="field-label" for="test-count">首轮用例数</label
                          ><input
                            id="test-count"
                            required
                            v-model.number="testCount"
                            type="number"
                            min="10"
                            max="200"
                          />
                        </div>
                      </div>
                      <label class="field-label" for="strategy">验证策略</label
                      ><select id="strategy" v-model="strategy">
                        <option value="shrink">对拍并缩减反例</option>
                        <option value="dual">只对拍，保留原始反例</option>
                        <option v-if="provider === 'live'" value="single">单 Agent 自查</option>
                      </select>
                    </details>
                    <div v-if="draft" class="draft-ready" role="status">
                      <CircleCheck :size="16" />题面已就绪，确认后开始测试
                    </div>
                    <button
                      v-else
                      type="submit"
                      class="primary-button full"
                      :class="{ 'draft-pending': pending && provider === 'live' }"
                      :disabled="pending || (provider === 'live' && !profileReady)"
                    >
                      <template v-if="pending">
                        <LoaderCircle class="spin" :size="17" />
                        <template v-if="provider === 'live'">
                          {{ mode === 'generate' ? 'Author 正在生成题目' : 'Author 正在解析题面' }}
                          <ElapsedTime :since="draftStartedAt" />
                        </template>
                        <template v-else>正在准备示例</template>
                      </template>
                      <template v-else>
                        {{ provider === 'demo' ? '预览题目' : mode === 'generate' ? '生成题目' : '解析题面' }}
                        <ArrowRight :size="17" />
                      </template>
                    </button>
                  </fieldset>
                </form>

                <div v-if="!draft" class="stage-side">
                  <PythonEditor
                    v-if="sideEditor"
                    v-model="candidate"
                    :statement="statement"
                    standalone
                    :disabled="pending"
                  />
                  <AgentFlow
                    :models="provider === 'live' ? roles : undefined"
                    :strategy="strategy"
                    :repair="autoRepair"
                    :metamorphic="provider === 'demo' ? metamorphic : undefined"
                    :example="provider === 'demo' ? exampleFor(preset, pairBug).rule : undefined"
                  />
                  <TransformDemo
                    v-if="provider === 'demo'"
                    :busy="busy"
                    v-model:version="codeVariant"
                    :preset="preset"
                    :pair-bug="pairBug"
                    :enabled="metamorphic"
                    @enable="metamorphic = true"
                    @run="runExample(true)"
                    @compare="page = 'experiments'"
                  />
                  <section v-else-if="!sideEditor" class="panel online-note">
                    <template v-if="pending">
                      <h2 role="status"><FilePlus2 :size="17" />下一步，确认题面</h2>
                      <p>草稿完成后，可以修改题意、输入范围和样例。确认后再开始测试。</p>
                    </template>
                    <template v-else>
                      <template v-if="mode === 'generate'">
                        <h2><FilePlus2 :size="17" />出题提示</h2>
                        <p>填写一个知识点即可。想指定题型，也可以加上输入范围或目标复杂度。</p>
                        <div class="topic-suggestions" v-if="!topic.trim()" role="group" aria-label="常用主题">
                          <button v-for="item in ['动态规划', '滑动窗口', '前缀和']" :key="item" @click="useTopic(item)">
                            {{ item }}<ArrowUpRight :size="13" />
                          </button>
                        </div>
                      </template>
                      <p v-else>
                        请写清输入格式、取值范围和样例。已有 Python 解法可以一起提交，留空则由 Solver 编写。
                      </p>
                      <p class="note-link">
                        支持整数数组、数组和 K、字符串，输出为一个整数。<button
                          class="text-link"
                          @click="navigate('guide')"
                        >
                          查看格式 <ArrowUpRight :size="13" />
                        </button>
                      </p>
                    </template>
                  </section>
                </div>

                <DraftReview
                  v-else
                  v-model:problem="draft.problem"
                  v-model:rules="liveRules"
                  v-model:relation="relationChoice"
                  :provider="provider"
                  :busy="busy"
                  :ready="!!liveReady"
                  @back="dismissDraft"
                  @start="start"
                  @settings="settings = true"
                />
              </div>
            </template>

            <template v-else>
              <div class="run-heading">
                <div>
                  <div class="run-title">
                    <h1>{{ job.title }}</h1>
                    <strong class="verdict" role="status" :class="job.status">
                      <LoaderCircle v-if="running" class="spin" :size="15" />
                      <CircleCheck v-else-if="job.status === 'passed'" :size="15" />
                      <CircleAlert v-else :size="15" />{{
                        job.status === 'passed' && metrics.repair_rounds
                          ? '修复后测试通过'
                          : stateText(job.status)
                      }}
                    </strong>
                  </div>
                  <p>
                    <span>{{ modelLabel(job) }}</span>
                    <span v-if="job.strategy">{{ strategyName(job.strategy) }}</span>
                    <span v-if="metrics.seconds"><Clock3 :size="13" /> {{ metrics.seconds }} 秒</span>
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
                  ><a
                    v-if="!running"
                    class="secondary-button export-button"
                    :href="'/api/jobs/' + job.id + '/export'"
                    ><Download :size="16" />导出题包</a
                  ><span v-else class="task-clock">
                    <Clock3 :size="16" />已用时 <ElapsedTime :since="job.created_at" />
                  </span>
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
                <button class="text-link" @click="openJob(job.resumed_from)">
                  #{{ job.resumed_from.slice(0, 8) }}</button
                >。
                <span v-if="job.resumed_rounds">沿用前 {{ job.resumed_rounds }} 轮修改。</span>
                耗时与调用量只统计本次续跑。
              </p>
              <div v-if="remaining.length" class="review-line">
                <strong>{{ remaining.length }} 个用例未通过</strong>
                <span v-if="job.request?.auto_repair === false">已关闭自动修复，保留原代码。</span>
                <span v-else-if="remaining.every((r: AnyData) => r.phase === '独立复检')"
                  >独立复检发现了新反例。</span
                >
                <span v-else-if="metrics.repair_rounds">已尝试修复 {{ metrics.repair_rounds }} 轮。</span>
                <button class="text-link" @click="showTests('remaining')">
                  查看失败用例 <ArrowUpRight :size="14" />
                </button>
              </div>
              <TestTimeline
                :key="job.id"
                :rows="job.tests"
                :active="activeTest"
                @inspect="inspect"
                @stage="showStage"
              />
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
                    <RelationPanel
                      :preferred="preferredExample"
                      v-if="overviewRelation && job.relation_count"
                      :key="job.id"
                      :job="job"
                    />
                    <RunProgress v-if="running" :job="job" :compact="!!failed" />
                    <template v-if="failed">
                      <CaseEvidence :row="failed" :job="job" :title="evidenceTitle" @inspect="inspect" />
                      <div v-if="job.diagnosis && failed.phase !== '独立复检'" class="diagnosis-card">
                        <div>
                          <small>错误诊断</small>
                          <h3>{{ job.diagnosis.summary }}</h3>
                          <details v-if="job.provider === 'live' && job.diagnosis.evidence">
                            <summary>诊断依据</summary>
                            <p>{{ job.diagnosis.evidence }}</p>
                          </details>
                          <button v-if="job.repairs.length" class="text-link" @click="showLastRepair">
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
                              <strong>{{ s.size }}</strong
                              ><small>{{ i ? '第 ' + i + ' 步' : '原输入' }}</small>
                            </button>
                          </template>
                        </div>
                        <div class="step-data">
                          <small>输入 · 长度 {{ viewedStep.size }}</small>
                          <pre>{{ viewedStep.input.trim() || '（空字符串）' }}</pre>
                        </div>
                      </div>
                    </template>
                    <div v-else-if="!running" class="verification-empty">
                      <div class="orbit-icon" :class="job.status">
                        <ShieldCheck v-if="job.status === 'passed'" :size="36" /><CircleAlert v-else :size="36" />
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
                      :preferred="preferredExample"
                      v-if="!overviewRelation && job.relation_count != null"
                      :key="job.id"
                      :job="job"
                    />
                    <PerformancePanel v-if="metrics.performance" :result="metrics.performance" :tests="job.tests" />
                    <p
                      v-else-if="job.request?.performance && job.status === 'needs_review'"
                      class="muted-note"
                    >
                      正确性测试尚未通过，已跳过规模测试。
                    </p>
                    <p v-if="job.status === 'needs_review' && !unresolved" class="muted-note">
                      {{ job.verdict }}
                    </p>
                    <details v-if="job.problem" class="run-details">
                      <summary>题面和运行详情</summary>
                      <p>
                        任务 <span class="mono">#{{ job.id.slice(0, 8) }}</span> · 随机种子
                        {{ job.seed ?? '—'
                        }}<template v-if="job.repairs.length"> · {{ job.repairs.length }} 轮修复</template>
                      </p>
                      <p v-if="job.provider === 'live' && job.model_roles">
                        初始代码
                        {{ job.request?.candidate?.trim() ? '输入的已有程序' : job.model_roles.solver }} ·
                        参考解 {{ job.model_roles.reference }} · 诊断 {{ job.model_roles.critic }} · 修复
                        {{ job.model_roles.repair }}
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
                        验证阶段调用 {{ metrics.llm.calls }} 次模型，{{ metrics.llm.reported_calls }}
                        次返回用量，共报告
                        {{ metrics.llm.input_tokens + metrics.llm.output_tokens }} tokens。
                      </p>
                      <p v-if="job.provider === 'live' && metrics.validation_seconds != null">
                        {{ job.resumed_from ? '继续运行后' : '题面确认后' }}，正确性验证共
                        {{ metrics.validation_seconds }} 秒，其中模型请求
                        {{ Number(metrics.llm.seconds).toFixed(2) }} 秒，Docker 批次
                        {{ metrics.batch_seconds }} 秒（含子进程 {{ metrics.process_seconds }} 秒）。
                        <template v-if="metrics.performance_seconds != null"
                          >另用 {{ metrics.performance_seconds }} 秒完成规模测试。</template
                        >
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
                    <div class="segmented code-switch">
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
                    <StatementReference :statement="job.problem?.statement" />
                    <CodeBlock
                      v-if="job[codeTab] || running"
                      :key="codeTab"
                      :code="job[codeTab]"
                      :label="codeTab + '.py'"
                    />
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
                      <button
                        v-if="testFilter === 'stage' && timelineFilter"
                        class="active stage-filter"
                        @click="testFilter = 'all'"
                      >
                        {{ timelineFilter.label }}{{ timelineFilter.failedOnly ? ' · 未通过' : '' }}
                        <X :size="13" /><span class="visually-hidden">清除筛选</span>
                      </button>
                      <button
                        v-if="remaining.length"
                        :class="{ active: testFilter === 'remaining' }"
                        :aria-pressed="testFilter === 'remaining'"
                        @click="testFilter = 'remaining'"
                      >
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
                            <td>{{ testStage(r) }}</td>
                            <td class="mono output-cell">
                              <span class="output-caption" aria-hidden="true">待检 / 参考</span>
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
                      <StatementReference :statement="job.problem?.statement" />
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
                  <AgentFlow
                    :key="job.id"
                    :job="job"
                    @progress="logLimit = $event"
                    @logs="showLogs"
                    @navigate="openAgentResult"
                  />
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
                    <div class="event-list" ref="logList" tabindex="0" role="region" aria-label="运行日志">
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

          <KeepAlive>
            <RunHistory
              v-if="page === 'history'"
              :history="history"
              :pending="pending"
              :time-text="timeText"
              :state-text="stateText"
              :model-label="modelLabel"
              @open="openJob"
              @refresh="refreshHistory"
              @create="newTask()"
            />
          </KeepAlive>
          <GuidePage
            v-if="page === 'guide'"
            :busy="busy"
            @challenge="runExample()"
            @settings="settings = true"
            @experiments="page = 'experiments'"
            @create="openFromGuide"
          />
        </template>
      </main>
    </div>

    <EnvironmentPanel
      v-if="settings"
      :health="health"
      :checking="checking"
      @close="settings = false"
      @refresh="refreshHealth"
    />
    <AppDialog
      v-if="selectedTest"
      wide
      :title="'测试用例 · ' + selectedTest.category"
      close-label="关闭详情"
      @close="selectedTest = null"
    >
      <div class="test-meta">
        <strong>{{ testStage(selectedTest) }}</strong>
        <span :class="{ passed: selectedTest.passed }">
          <CircleCheck v-if="selectedTest.passed" :size="15" /><CircleAlert v-else :size="15" />
          {{ selectedTest.passed ? '通过' : '未通过' }}
        </span>
      </div>
      <RelationProof v-if="selectedTest.relation" :row="selectedTest" />
      <label class="field-label">{{ selectedTest.relation ? '变形输入' : '输入' }}</label>
      <pre class="config-code">{{ selectedTest.input }}</pre>
      <div class="two-fields">
        <div>
          <label class="field-label">待检程序 · {{ resultLabel(selectedTest.candidate) }}</label>
          <pre class="config-code">{{
            (selectedTest.candidate.stdout + ' ' + selectedTest.candidate.stderr).trim() || '(无输出)'
          }}</pre>
          <small>{{ selectedTest.candidate.ms }} ms</small>
        </div>
        <div>
          <label class="field-label">参考程序 · {{ resultLabel(selectedTest.reference) }}</label>
          <pre class="config-code">{{
            (selectedTest.reference.stdout + ' ' + selectedTest.reference.stderr).trim() || '(无输出)'
          }}</pre>
          <small>{{ selectedTest.reference.ms }} ms</small>
        </div>
      </div>
      <template v-if="selectedTest.expected != null"
        ><label class="field-label"
          >题面期望输出{{ String(selectedTest.expected) === noSolution ? ' · 无解' : '' }}</label
        >
        <pre class="config-code">{{ selectedTest.expected }}</pre>
      </template>
    </AppDialog>
  </div>
</template>

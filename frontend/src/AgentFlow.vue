<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { Shrink, GitCompareArrows, Pause, Play, RotateCcw, Network, ArrowRight, X } from 'lucide-vue-next'
import { agentResult, type Destination } from './agentResult'
import AgentAvatar from './AgentAvatar.vue'
type Row = Record<string, any>
const props = defineProps<{
  job?: Row
  models?: Record<string, string>
  example?: string
  strategy?: string
  metamorphic?: boolean
  repair?: boolean
}>()
const emit = defineEmits<{
  progress: [count: number]
  logs: [agent: string]
  navigate: [target: Destination]
}>()
const nodes = [
  {
    id: 'author',
    input: '知识点或已有题面',
    output: '题目、约束和样例',
    name: 'Author',
    label: '题目审查',
    x: 10,
    y: 48,
    tip: '根据知识点出题，也能从已有题面中整理输入格式和数据范围。',
  },
  {
    id: 'solver',
    input: '题目与数据范围',
    output: '待检程序',
    name: 'Solver',
    label: '高效解',
    x: 30,
    y: 24,
    tip: '编写解法或接收已有代码，再根据诊断意见修改程序。',
  },
  {
    id: 'reference',
    input: '同一题面',
    output: '独立的参考程序',
    name: 'Reference',
    label: '参考解',
    x: 30,
    y: 72,
    tip: '独立求解同一道题，不读取 Solver 的代码，用小规模数据核对答案。',
  },
  {
    id: 'tester',
    input: '题目与两份程序',
    output: '逐组执行结果',
    name: 'Tester',
    label: '双解对拍',
    x: 50,
    y: 48,
    tip: '根据题目约束设计测试用例，比较两份程序在相同输入下的输出。',
  },
  {
    id: 'relation',
    input: '原始输入和变换规则',
    output: '两次输出的对照',
    name: '变形测试',
    label: '变形测试',
    x: 70,
    y: 24,
    icon: GitCompareArrows,
    tip: '按题意变换输入，检查两次输出之间的关系。违反规则时，保留两组输入和输出供诊断。',
  },
  {
    id: 'shrinker',
    input: '失败用例',
    output: '可复现错误的短反例',
    name: '反例缩减',
    label: '反例缩减',
    x: 70,
    y: 72,
    icon: Shrink,
    tip: '当两份程序的答案不同时，尝试删减输入，找出仍能让两份答案不同的短反例。',
  },
  {
    id: 'critic',
    input: '失败用例和程序输出',
    output: '出错的程序和修改建议',
    name: 'Critic',
    label: '诊断修复',
    x: 90,
    y: 48,
    tip: '分析失败用例，定位出错的程序，交给对应角色修复。',
  },
]
const edges = [
  ['author', 'solver', 'M10 48 C24 48 16 24 30 24'],
  ['author', 'reference', 'M10 48 C24 48 16 72 30 72'],
  ['solver', 'tester', 'M30 24 C44 24 36 48 50 48'],
  ['reference', 'tester', 'M30 72 C44 72 36 48 50 48'],
  ['tester', 'relation', 'M50 48 C64 48 56 24 70 24'],
  ['tester', 'shrinker', 'M50 48 C64 48 56 72 70 72'],
  ['relation', 'shrinker', 'M70 24 C76 35 80 30 80 44 V52 C80 66 76 61 70 72'],
  ['relation', 'critic', 'M70 24 C84 24 76 48 90 48'],
  ['shrinker', 'critic', 'M70 72 C84 72 76 48 90 48'],
  ['tester', 'critic', 'M50 48 C60 48 56 54 66 54 H74 C84 54 80 48 90 48'],
  ['critic', 'solver', 'M90 48 C90 14 88 3 75 3 H45 C36 3 30 7 30 24'],
  ['critic', 'reference', 'M90 48 C106 48 104 100 85 100 H50 C36 100 44 72 30 72'],
]
function omitted(id: string) {
  if (props.job) {
    if (last(id)) return false
    if (finished.value) return true
    if (id === 'relation') return props.job.request?.relation_profile === 'off'
    if (id === 'shrinker') return props.job.strategy !== 'shrink'
    return id === 'critic' && props.job.strategy === 'single'
  }
  if (id === 'relation') return props.metamorphic === false
  if (id === 'shrinker') return props.strategy !== 'shrink'
  if (id === 'critic') return props.strategy === 'single'
  return false
}
function skippedReason(id: string) {
  const { job } = props
  const strategy = job?.strategy ?? props.strategy
  if (id === 'relation') {
    if (job?.request?.relation_profile === 'off' || (!job && props.metamorphic === false))
      return '本次未开启变形测试。'
    if (job?.relation_check?.enabled === false) return job.relation_check.message
  }
  if (id === 'shrinker') {
    if (strategy === 'dual') return '选择了「只对拍」，诊断时保留原始反例。'
    if (strategy === 'shrink' && job?.metrics) return '本次没有需要缩减的双解分歧。'
  }
  if (strategy === 'single' && (id === 'critic' || id === 'shrinker'))
    return '单 Agent 自查在测试前完成，不进入反例缩减和诊断。'
  const metrics = job?.metrics
  if (id === 'critic' && metrics?.initial_total && metrics.initial_passed === metrics.initial_total)
    return '首轮测试全部通过，无需诊断。'
  return '本次任务没有执行这一步。'
}

// Trace each round separately. A relation violation keeps both inputs, while a
// disagreement found during the same test can itself be selected for reduction.
const evidenceFlow = computed(() => {
  const paths = new Set<string>()
  let latest = ''
  const job = props.job
  if (!job) return { paths, latest }
  let round = job.resumed_rounds ?? 0
  let reduced = false
  for (const e of visible.value) {
    if ((e.agent === 'solver' || e.agent === 'reference') && e.message.includes('次修改已保存')) {
      round++
      reduced = false
    }
    if (e.agent !== 'critic' && e.agent !== 'shrinker') continue
    if (reduced && e.agent === 'shrinker') continue
    const source =
      (e.agent === 'critic' ? job.repairs?.[round]?.evidence : undefined) ??
      (job.failure?.round === round ? job.failure : undefined) ??
      job.tests?.find((t: Row) => t.round === round && t.phase !== '独立复检' && !t.passed)
    const from = reduced ? 'shrinker' : source?.phase === '变形测试' ? 'relation' : 'tester'
    latest = from + ':' + e.agent
    paths.add(latest)
    if (e.agent === 'shrinker') reduced = true
  }
  return { paths, latest }
})
const receivesEvidence = (id: string) => id === 'critic' || id === 'shrinker'
const links = computed(() =>
  edges.filter(([from, to]) => {
    if (from === 'critic') {
      if (!props.job)
        return (
          (preview.value ? focus.value : spotlight.value) === 'critic' &&
          to === 'solver' &&
          props.repair !== false &&
          !omitted('critic')
        )
      return visible.value.some((e) => e.agent === to && e.message.includes('次修改已保存'))
    }
    if (omitted(from) || omitted(to)) return false
    if (props.job && receivesEvidence(to)) return evidenceFlow.value.paths.has(from + ':' + to)
    if (from === 'relation' && to === 'shrinker') return false
    if (props.job && from === 'tester') return !!last(to)
    if (from === 'tester' && to === 'critic') return omitted('shrinker') && omitted('relation')
    return true
  }),
)
const events = computed<Row[]>(() => props.job?.events || [])
const returns = computed(() => links.value.filter(([from]) => from === 'critic'))
const live = computed(() => ['running', 'queued'].includes(props.job?.status))
const step = ref(0),
  playing = ref(false),
  speed = ref(1),
  focus = ref('')
const hovered = ref('')
const keyboard = ref('')
const spotlight = computed(() => hovered.value || keyboard.value || focus.value)
const related = computed(() => {
  const id = spotlight.value
  const nearby = new Set([id])
  for (const [from, to] of links.value) {
    if (from === id) nearby.add(to)
    if (to === id) nearby.add(from)
  }
  return nearby
})
const graph = ref<HTMLElement>()
function moveFocus(event: KeyboardEvent) {
  const controls = Array.from(graph.value!.querySelectorAll('button'))
  const i = controls.indexOf(event.target as HTMLButtonElement)
  const offset: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }
  if (i < 0 || !offset[event.key]) return
  event.preventDefault()
  hovered.value = ''
  controls[(i + offset[event.key] + controls.length) % controls.length].focus()
}
function closeDetail() {
  if (!focus.value) return
  const button = graph.value?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')
  stopPreview()
  button?.focus({ preventScroll: true })
}
const visible = computed(() => events.value.slice(0, step.value))
watch(step, (count) => emit('progress', count))
const finished = computed(() => !!props.job && !live.value && step.value === events.value.length)
const current = computed(() => visible.value.at(-1))
const active = computed(() => focus.value || current.value?.agent || '')
const node = computed(() => nodes.find((n) => n.id === active.value))
const last = (id: string) => visible.value.filter((e: Row) => e.agent === id).at(-1)
const criticOnly = computed(() =>
  props.job
    ? props.job.request?.auto_repair === false
    : props.repair === false && props.strategy !== 'single',
)
function nodeLabel(n: (typeof nodes)[number]) {
  return n.id === 'critic' && criticOnly.value ? '错误诊断' : n.label
}
function nodeTip(n: (typeof nodes)[number]) {
  if (omitted(n.id)) return skippedReason(n.id)
  if (n.id === 'critic' && criticOnly.value) return '分析失败用例并定位错误，保留原代码。'
  return n.id === 'relation' && props.example ? props.example : n.tip
}
const currentModel = computed(() => props.models?.[active.value])
const event = computed(() => (focus.value ? last(focus.value) : current.value))
const result = computed(() =>
  finished.value && focus.value && props.job && event.value && event.value.status !== 'error'
    ? agentResult(focus.value, props.job)
    : undefined,
)
const detailText = computed(() => {
  if (!node.value) return ''
  if (!props.job || omitted(node.value.id)) return nodeTip(node.value)
  if (result.value) return result.value.text
  if (event.value) return event.value.message
  return '当前进度下还没有该步骤的记录。'
})
const isAlarm = computed(() => event.value?.status === 'error')
const progressPct = computed(() =>
  events.value.length > 1 ? ((step.value - 1) / (events.value.length - 1)) * 100 : 100,
)
const markers = computed(() => {
  const list: { label: string; index: number; alert: boolean }[] = []
  let repairs = 0
  events.value.forEach((item, i) => {
    if (item.status === 'error' && !list.length) list.push({ label: '首次异常', index: i + 1, alert: true })
    if ((item.agent === 'solver' || item.agent === 'reference') && item.message.includes('次修改已保存'))
      list.push({ label: '修复 ' + ++repairs, index: i + 1, alert: false })
    if (item.agent === 'tester' && item.message.startsWith('独立复检 ') && item.status !== 'running')
      list.push({ label: '独立复检', index: i + 1, alert: item.status === 'error' })
  })
  return list
})
const highlight = computed(() => {
  if (event.value?.agent !== 'relation' || event.value?.status !== 'error') return
  const round =
    events.value.slice(0, event.value.id).filter((e) => e.agent === 'relation' && e.status === 'running')
      .length - 1
  return props.job?.tests?.find((row: Row) => row.round === round && row.relation?.violations.length)
})
watch(
  () => events.value.length,
  (v) => {
    step.value = v
  },
  { immediate: true },
)
let timer: ReturnType<typeof setInterval> | undefined
function pause() {
  clearInterval(timer)
  playing.value = false
}
function start() {
  pause()
  focus.value = ''
  if (step.value >= events.value.length) step.value = 1
  playing.value = true
  timer = setInterval(() => {
    if (step.value < events.value.length) step.value++
    if (step.value >= events.value.length) pause()
  }, 1050 / speed.value)
}
function inspect(id: string) {
  pause()
  focus.value = !preview.value && focus.value === id ? '' : id
  preview.value = false
}
function seek() {
  pause()
  focus.value = ''
}
function jump(index: number) {
  seek()
  step.value = index
}
function faster() {
  speed.value = speed.value === 1 ? 2 : speed.value === 2 ? 4 : 1
  if (playing.value) start()
}
const preview = ref(false)
function previewFlow() {
  if (preview.value) {
    stopPreview()
    return
  }
  const path = nodes.filter((n) => !omitted(n.id))
  let i = 0
  focus.value = path[0].id
  preview.value = true
  timer = setInterval(() => {
    if (++i === path.length) stopPreview()
    else focus.value = path[i].id
  }, 3000)
}
function stopPreview() {
  pause()
  preview.value = false
  focus.value = ''
}
watch([() => props.strategy, () => props.metamorphic, () => props.repair, () => props.example], stopPreview)
onUnmounted(pause)
</script>
<template>
  <section
    @keydown.esc="closeDetail"
    class="flow-map"
    aria-label="智能体协作"
    :class="{ preview: !job, alarming: isAlarm }"
  >
    <header>
      <strong>
        <span class="head-icon"><Network :size="15" /></span>
        <span>智能体协作</span>
      </strong>
      <button v-if="!job" class="preview-hint" @click="previewFlow">
        <Pause v-if="preview" :size="13" /><Play v-else :size="13" />{{ preview ? '停止预览' : '演示流程' }}
      </button>
      <span v-else-if="live" class="live"><i class="pulse"></i>实时执行</span>
      <div v-else-if="events.length" class="controls">
        <button @click="faster" aria-label="回放速度" :title="'回放速度 · ' + speed + ' 倍'">
          {{ speed }}×
        </button>
        <button class="play-btn" @click="playing ? pause() : start()">
          <Pause v-if="playing" :size="13" /><RotateCcw v-else-if="step === events.length" :size="13" /><Play
            v-else
            :size="13"
          />{{ playing ? '暂停' : step === events.length ? '回放协作' : '继续播放' }}
        </button>
      </div>
    </header>
    <div class="graph" ref="graph" @keydown="moveFocus" :class="{ tracing: spotlight }">
      <svg class="wires" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <g
          v-for="[from, to, path] in links"
          :key="from + to"
          :data-from="from"
          :data-to="to"
          :class="{ connected: spotlight === from || spotlight === to }"
        >
          <path :d="path" :class="{ visited: job && last(from) && last(to), back: from === 'critic' }" />
          <path
            v-if="
              from !== 'critic' && (!job || live || playing || focus) &&
              (!job || focus || !receivesEvidence(to) || evidenceFlow.latest === from + ':' + to) &&
              ((active === to && (!job || last(from))) || (focus === from && !job))
            "
            :d="path"
            class="travel"
          />
        </g>
      </svg>
      <span
        v-for="[, to] in returns"
        :key="to"
        class="return-arrow"
        :class="{ lower: to === 'reference', dimmed: spotlight && spotlight !== 'critic' && spotlight !== to }"
        aria-hidden="true"
      />
      <button
        v-for="n in nodes"
        :key="n.id"
        :style="{ left: n.x + '%', top: n.y + '%' }"
        :aria-expanded="!preview && focus === n.id"
        :aria-label="nodeLabel(n)"
        :aria-description="nodeTip(n)"
        :title="omitted(n.id) ? nodeTip(n) : undefined"
        @pointerenter="
          (event) => {
            if (event.pointerType === 'mouse') hovered = n.id
          }
        "
        @pointerleave="hovered = ''"
        @focus="
          (event) => {
            if ((event.target as HTMLElement).matches(':focus-visible')) keyboard = n.id
          }
        "
        @blur="keyboard = ''"
        :class="[
          last(n.id)?.status,
          { chosen: active === n.id, muted: omitted(n.id), distant: spotlight && !related.has(n.id) },
        ]"
        @click="inspect(n.id)"
      >
        <span class="node">
          <span v-if="n.icon" class="tool"><component :is="n.icon" /></span>
          <AgentAvatar v-else :role="n.id" class="robot" />
          <i v-if="last(n.id)" class="dot" />
        </span>
        <b>{{ nodeLabel(n) }}</b>
      </button>
    </div>
    <div v-if="!live && markers.length > 1" class="markers">
      <span>关键事件</span>
      <button
        v-for="m in markers"
        :key="m.index"
        :aria-pressed="step === m.index"
        :class="{ alarm: m.alert, selected: step === m.index }"
        @click="jump(m.index)"
      >
        {{ m.label }}
      </button>
    </div>
    <div class="caption" aria-live="polite" :class="{ alarm: isAlarm }">
      <div v-if="node && focus && !preview" class="detail">
        <div class="detail-title">
          <strong>{{ node.name }}</strong>
          <span v-if="currentModel && !omitted(node.id)" class="model">{{ currentModel }}</span>
          <div v-if="!job && !currentModel && !omitted(node.id)" class="transfer">
            <span>{{ node.input }}</span
            ><ArrowRight :size="15" /><span>{{ node.output }}</span>
          </div>
          <button v-if="result?.to" class="trace" @click="emit('navigate', result.to)">
            {{ result.link }} <ArrowRight :size="14" />
          </button>
          <button v-if="job && event" class="trace" @click="emit('logs', node.id)">
            查看日志 <ArrowRight :size="14" />
          </button>
          <button class="dismiss" aria-label="收起角色详情" @click="closeDetail"><X :size="16" /></button>
        </div>
        <div v-if="!job && currentModel && !omitted(node.id)" class="transfer">
          <span>{{ node.input }}</span
          ><ArrowRight :size="15" /><span>{{ node.output }}</span>
        </div>
        <p>{{ detailText }}</p>
      </div>
      <template v-else>
        <strong v-if="job || node">{{ job ? (node ? nodeLabel(node) : '系统') : node?.name }}</strong>
        <span v-if="job">{{ event?.message || '这一步还没有记录' }}</span>
        <span v-else-if="node"
          ><template v-if="currentModel && !omitted(node.id)">{{ currentModel }} · </template
          >{{ nodeTip(node) }}</span
        >
        <span v-else class="hint"
          ><span class="key"><i />智能体</span><span class="key"><i />验证工具</span
          ><span>点击节点查看分工</span></span
        >
      </template>
    </div>
    <div v-if="highlight" class="flash">
      <span class="flash-tag">{{ highlight.relation.name }}</span>
      <span
        v-for="key in ['candidate', 'reference']"
        :key="key"
        :class="{ broken: highlight.relation.violations.includes(key) }"
      >
        {{ key === 'candidate' ? '待检' : '参考' }}　{{ highlight.relation.before[key].stdout.trim() }} →
        {{ highlight[key].stdout.trim() }}
      </span>
    </div>
    <div v-if="job && events.length" class="scrub">
      <span>{{ live ? 'LIVE' : '事件' }} {{ step }} / {{ events.length }}</span>
      <div v-if="!live" class="scrub-track">
        <div class="scrub-fill" :style="{ width: progressPct + '%' }"></div>
        <input
          aria-label="协作事件进度"
          type="range"
          min="1"
          :max="events.length"
          v-model.number="step"
          @input="seek"
        />
      </div>
      <span v-if="event">{{ new Date(event.at).toLocaleTimeString('zh-CN', { hour12: false }) }}</span>
    </div>
  </section>
</template>
<style scoped>
.flow-map {
  isolation: isolate;
  position: relative;
  min-width: 0;
  container-type: inline-size;
  padding: 17px 20px 15px;
  border-radius: var(--radius-lg);
  --wire: #a7b8df;
  --grid-dot: #97aada60;
  --canvas: linear-gradient(116deg, #edf4ff, #edf0ff 53%, #eaeefe);
  --canvas-accent: #e0e5ff;
  --node-shadow: #42579d3d;
  --flow-focus: #436ae1;
  --label: #2f405f;
  --meta: #536588;
  --tool: #fbfcff;
  --tool-border: #c0cfee;
  --dim: #53658823;
  color: var(--ink);
  background: radial-gradient(ellipse 58% 70% at 50% 55%, var(--canvas-accent), transparent), var(--canvas);
  border: 1px solid var(--dim);
}
:global([data-theme='dark'] .flow-map) {
  --wire: #687caa;
  --grid-dot: #8398c84f;
  --canvas: linear-gradient(115deg, #19243b, #202943 55%, #20263e);
  --canvas-accent: #2a3458;
  --node-shadow: #080d225c;
  --flow-focus: #aac5ff;
  --label: #e7ecff;
  --meta: #b8c6e8;
  --tool: #344467;
  --tool-border: #5a6f9f;
  --dim: #cdd8ff26;
}
.flow-map::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background: radial-gradient(var(--grid-dot) 0.9px, transparent 1px) center / 17px 17px;
  mask-image: linear-gradient(transparent, #000 24%, #000 68%, transparent 96%);
}
header,
header strong,
header button,
.controls,
.markers,
.caption,
.hint,
.key,
.flash,
.scrub,
.live {
  display: flex;
  align-items: center;
}
header {
  justify-content: space-between;
  gap: 5px;
}
header strong {
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
}
.head-icon {
  display: grid;
  place-items: center;
  color: var(--brand);
}
.head-icon svg {
  width: 18px;
  height: 18px;
}
.flow-map button:focus-visible {
  outline-color: var(--brand);
}
header button,
.markers button {
  font-size: 12px;
  color: var(--label);
  gap: 6px;
  line-height: 1.35;
  padding: 7px 10px;
  background: color-mix(in srgb, var(--tool) 60%, transparent);
  border: 1px solid transparent;
  border-radius: 22px;
}
header button:hover,
.markers button:hover,
.markers .selected {
  color: var(--brand);
  background: var(--tool);
  border-color: var(--tool-border);
}
.controls,
.live {
  gap: 6px;
  font-size: 12px;
}
.pulse,
.dot {
  height: 7px;
  width: 7px;
  border-radius: 50%;
  background: var(--brand);
}
.graph {
  position: relative;
  height: clamp(224px, 43cqw, 251px);
  margin: 6px -6px 11px;
  --size: clamp(46px, 11.9cqw, 78px);
}
.wires {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
}
.wires path {
  vector-effect: non-scaling-stroke;
  fill: none;
  stroke: var(--wire);
  stroke-width: 1.5;
  stroke-linecap: round;
}
.wires .visited {
  stroke: color-mix(in srgb, var(--wire) 54%, var(--flow-focus));
}
.wires .back {
  stroke: color-mix(in srgb, var(--flow-focus) 70%, var(--wire));
}
.return-arrow {
  position: absolute;
  top: 3%;
  left: 53%;
  width: 7px;
  height: 7px;
  border: solid var(--flow-focus);
  border-width: 0 0 2px 2px;
  transform: translateY(-50%) rotate(45deg);
  pointer-events: none;
  transition: opacity .16s;
}
.return-arrow.lower {
  top: 100%;
  left: 59%;
}
.return-arrow.dimmed {
  opacity: .22;
}
.wires .travel {
  stroke: var(--flow-focus);
  stroke-width: 2.5;
  stroke-dasharray: 6 72;
  animation: signal 2.2s linear infinite;
}
@keyframes signal {
  to {
    stroke-dashoffset: -156;
  }
}
.wires g {
  transition: opacity 0.16s;
}
.tracing .wires g:not(.connected) {
  opacity: 0.22;
}
.wires .connected path:not(.travel) {
  stroke: var(--flow-focus);
  stroke-width: 2;
}
.graph .distant:not(.chosen) .node {
  opacity: 0.58;
}
.graph button {
  position: absolute;
  transform: translate(-50%, -50%);
  width: 19%;
  height: var(--size);
  border-radius: 14px;
  transition: opacity 0.2s;
}
.node {
  display: grid;
  place-items: center;
  position: relative;
  isolation: isolate;
  height: 100%;
  width: var(--size);
  margin: auto;
  transition:
    transform 0.22s var(--ease),
    opacity 0.18s;
}
.node::before {
  content: '';
  inset: 12%;
  border-radius: 50%;
  position: absolute;
  z-index: -1;
  background: var(--canvas-accent);
}
.robot {
  width: 100%;
  height: 100%;
  filter: drop-shadow(0 4px 5px var(--node-shadow));
}
.graph button b {
  position: absolute;
  top: 100%;
  left: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
  font-size: clamp(13px, 2.5cqw, 14px);
  line-height: 20px;
  font-weight: 570;
  color: var(--label);
  letter-spacing: 0.015em;
}
.graph .muted {
  opacity: 0.88;
  filter: grayscale(1);
}
.graph button:hover,
.graph button.chosen {
  opacity: 1;
}
.graph button:is(:hover, .chosen, :focus-visible) .node {
  transform: translateY(-3px) scale(1.08);
}
.graph button:is(:hover, .chosen, :focus-visible) .node::before {
  box-shadow: 0 0 0 6px var(--brand-glow);
}
.graph button:is(:hover, .chosen, :focus-visible) b {
  color: var(--brand);
  font-weight: 650;
}
.tool {
  color: var(--flow-focus);
  display: grid;
  place-items: center;
  width: 72%;
  height: 72%;
  border: 1px solid var(--tool-border);
  border-radius: 26%;
  background: var(--tool);
  box-shadow: 0 2px 5px var(--dim);
}
.tool svg {
  stroke-width: 1.8;
  width: 52%;
  height: 52%;
}
.dot {
  position: absolute;
  right: 3%;
  top: 12%;
  width: 9px;
  height: 9px;
  border: 1.5px solid var(--tool);
  background: var(--success);
}
.running .dot {
  background: var(--brand);
  box-shadow: 0 0 0 4px var(--brand-glow);
}
.error .dot {
  background: var(--danger);
}
.caption {
  gap: 12px;
  font-size: 13px;
  color: var(--label);
  border-top: 1px solid var(--dim);
  min-height: 36px;
  padding-top: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}
.detail {
  width: 100%;
  min-width: 0;
}
.detail-title,
.transfer,
.trace {
  display: flex;
  align-items: center;
  gap: 8px;
}
.detail-title {
  margin-top: -5px;
}
.detail-title strong {
  font-size: 14px;
}
.detail-title .model {
  color: var(--meta);
  overflow-wrap: anywhere;
}
.transfer {
  color: var(--ink);
  font-weight: 550;
  margin: 2px 0;
}
.transfer svg {
  color: var(--flow-focus);
  flex-shrink: 0;
}
.detail-title button {
  color: var(--brand);
  border-radius: 18px;
  min-height: 32px;
  justify-content: center;
}
.detail-title button:hover {
  background: var(--tool);
}
.detail-title .transfer {
  margin: 0 0 0 4px;
  padding-left: 12px;
  border-left: 1px solid var(--dim);
}
.trace {
  margin-left: auto;
  padding: 0 6px;
}
.trace + .trace {
  margin-left: 0;
}
@container (max-width: 395px) {
  .detail-title {
    gap: 4px;
  }
  .trace {
    padding: 0 3px;
  }
  .trace svg {
    display: none;
  }
  .detail-title:has(.transfer) {
    flex-wrap: wrap;
  }
  .detail-title .transfer {
    order: 3;
    flex-basis: 100%;
    border: 0;
    padding: 0;
    margin: 0;
  }
}
.detail-title .dismiss {
  display: grid;
  place-items: center;
  min-width: 32px;
  margin-right: -6px;
  color: var(--meta);
}
.detail-title :not(.trace) + .dismiss {
  margin-left: auto;
}
.detail p {
  margin: 0;
}
.caption strong {
  flex: none;
  color: var(--brand);
  font-weight: 600;
}
.hint {
  width: 100%;
  font-size: 13px;
  gap: 18px;
  color: var(--meta);
}
.hint > span:last-child {
  margin-left: auto;
}
.key {
  gap: 7px;
}
.key i {
  width: 8px;
  height: 8px;
  background: var(--flow-focus);
  border-radius: 50%;
}
.key:nth-child(2) i {
  background: var(--tool);
  border-radius: 2px;
  border: 1px solid var(--wire);
}
.markers {
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12px;
  margin-bottom: 12px;
  color: var(--meta);
}
.markers > span {
  margin-right: auto;
}
.markers button {
  font-size: 12px;
  padding: 5px 9px;
  border-radius: 20px;
}
.alarm,
.markers .alarm,
.alarm strong,
.broken {
  color: var(--danger);
}
.markers .alarm.selected {
  background: var(--danger-soft);
  border-color: var(--danger-border);
}
.flash {
  gap: 8px;
  font-size: 12px;
  background: var(--tool);
  border-radius: 6px;
  flex-wrap: wrap;
  padding: 8px 12px;
  margin-top: 10px;
}
.scrub {
  gap: 10px;
  justify-content: space-between;
  margin-top: 12px;
  font: 12px var(--font-mono);
  color: var(--meta);
}
.scrub-track {
  position: relative;
  flex: 1;
  height: 4px;
  background: var(--dim);
  border-radius: 4px;
}
.scrub-fill {
  background: var(--flow-focus);
  height: 100%;
  border-radius: inherit;
}
.scrub input[type='range'] {
  position: absolute;
  inset: -9px 0 auto 0;
  height: 22px;
  border: 0;
  padding: 0;
  margin: 0;
  appearance: none;
  background: transparent;
  cursor: pointer;
  box-shadow: none;
}
.scrub input::-webkit-slider-thumb {
  appearance: none;
  background: var(--brand);
  height: 12px;
  width: 12px;
  border-radius: 50%;
}
.scrub input:focus-visible {
  outline: 2px solid var(--brand);
}
@container (max-width:500px) {
  .graph {
    height: 200px;
    margin: 4px -10px 12px;
  }
  .graph button b {
    font-size: 12px;
  }
  header strong {
    font-size: 14px;
    gap: 6px;
  }
  .caption {
    font-size: 12px;
  }
}
@container (max-width:350px) {
  .graph {
    --size: 39px;
    height: 172px;
  }
  .graph button b {
    font-size: 12px;
  }
  .hint {
    gap: 12px;
    font-size: 11px;
  }
  .markers > span,
  .head-icon {
    display: none;
  }
  header button {
    padding-inline: 6px;
  }
  .markers button {
    font-size: 11px;
  }
}
@container (max-width: 265px) {
  .graph button b {
    font-size: 11px;
  }
}
@media (max-height: 815px) and (min-width: 931px) {
  .preview .graph {
    height: 202px;
    --size: clamp(42px, 11.5cqw, 64px);
  }
}
</style>

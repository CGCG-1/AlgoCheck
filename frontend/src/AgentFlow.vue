<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import {
  BookOpen,
  Code2,
  ShieldCheck,
  FlaskConical,
  Shrink,
  ScanLine,
  GitCompareArrows,
  Pause,
  Play,
  RotateCcw,
  Network,
} from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{ job?: Row; preset?: string }>()
const emit = defineEmits<{ progress: [count: number] }>()
const examples: Record<string, string> = {
  pairs: '所有数加 2，上限 K 加 4，能配成的数对应该一样多。',
  subarray: '把数组倒过来，最大连续子数组和应该不变。',
  unique: '把 a 和 b 互换，最长无重复子串的长度应该不变。',
}
const nodes = [
  {
    id: 'author',
    label: '题目审查',
    kind: 'AGENT',
    icon: BookOpen,
    x: 9,
    y: 45,
    tip: '先核对题面、输入范围和样例，确保结构化约束明确无歧义。',
  },
  {
    id: 'solver',
    label: '高效解',
    kind: 'AGENT',
    icon: Code2,
    x: 29,
    y: 23,
    tip: '使用提交的程序，或根据冻结题面独立编写目标复杂度解法。',
  },
  {
    id: 'reference',
    label: '参考解',
    kind: 'AGENT',
    icon: ShieldCheck,
    x: 29,
    y: 68,
    tip: '互不见代码，另写一份小规模枚举解法作为交叉参考视角。',
  },
  {
    id: 'tester',
    label: '双解对拍',
    kind: 'TOOL',
    icon: FlaskConical,
    x: 49,
    y: 45,
    tip: '在边界、定向、枚举与随机输入上执行两份程序，比对输出与样例。',
  },
  {
    id: 'relation',
    label: '变形测试',
    kind: 'TOOL',
    icon: GitCompareArrows,
    x: 69,
    y: 23,
    tip: '例如把数组倒过来，最大连续子数组和应该不变，可捕捉双解同源错误。',
  },
  {
    id: 'shrinker',
    label: '反例缩减',
    kind: 'TOOL',
    icon: Shrink,
    x: 69,
    y: 68,
    tip: '在保持输入合法与输出分歧的前提下，逐步将反例缩减至极简规模。',
  },
  {
    id: 'critic',
    label: '诊断修复',
    kind: 'AGENT',
    icon: ScanLine,
    x: 90,
    y: 45,
    tip: '依据反例证据归因到待检程序、参考解或题面规范，修复后全量回归。',
  },
]
const edges = [
  ['author', 'solver', 'M9 45 H14 Q19 45 19 35 V33 Q19 23 24 23 H29'],
  ['author', 'reference', 'M9 45 H14 Q19 45 19 55 V58 Q19 68 24 68 H29'],
  ['solver', 'tester', 'M29 23 H34 Q39 23 39 33 V35 Q39 45 44 45 H49'],
  ['reference', 'tester', 'M29 68 H34 Q39 68 39 58 V55 Q39 45 44 45 H49'],
  ['tester', 'relation', 'M49 45 H54 Q59 45 59 35 V33 Q59 23 64 23 H69'],
  ['tester', 'shrinker', 'M49 45 H54 Q59 45 59 55 V58 Q59 68 64 68 H69'],
  ['relation', 'critic', 'M69 23 H74 Q79 23 79 33 V35 Q79 45 84 45 H90'],
  ['shrinker', 'critic', 'M69 68 H74 Q79 68 79 58 V55 Q79 45 84 45 H90'],
  ['critic', 'solver', 'M90 45 V83 Q90 94 85 94 H12 Q9 94 9 84 V79 Q9 68 14 68 H20 V23 H29'],
  ['critic', 'reference', 'M90 45 V83 Q90 94 85 94 H34 Q29 94 29 84 V68'],
]
const events = computed<Row[]>(() => props.job?.events || [])
const live = computed(() => ['running', 'queued'].includes(props.job?.status))
const step = ref(0),
  playing = ref(false),
  speed = ref(1),
  focus = ref('')
const visible = computed(() => events.value.slice(0, step.value))
watch(step, (count) => emit('progress', count))
const current = computed(() => visible.value.at(-1))
const active = computed(() => focus.value || current.value?.agent || 'relation')
const node = computed(() => nodes.find((n) => n.id === active.value))
const last = (id: string) => visible.value.filter((e: Row) => e.agent === id).at(-1)
const event = computed(() => (focus.value ? last(focus.value) : current.value))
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
    focus.value = ''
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
  focus.value = focus.value === id ? '' : id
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
onUnmounted(pause)
</script>
<template>
  <section class="flow-map" :class="{ preview: !job, alarming: isAlarm }">
    <header>
      <strong>
        <span class="head-icon"><Network :size="15" /></span>
        <span>Agent 协作图</span>
      </strong>
      <span v-if="!job" class="preview-hint">流程预览 · 点击节点</span>
      <span v-else-if="live" class="live"><i class="pulse"></i>实时执行</span>
      <div v-else-if="events.length" class="controls">
        <button @click="faster" aria-label="回放速度">{{ speed }}×</button>
        <button class="play-btn" @click="playing ? pause() : start()">
          <Pause v-if="playing" :size="13" /><RotateCcw
            v-else-if="step === events.length"
            :size="13"
          /><Play v-else :size="13" />{{
            playing ? '暂停' : step === events.length ? '回放协作' : '继续播放'
          }}
        </button>
      </div>
    </header>
    <div class="graph">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <g v-for="([from, to, path], index) in edges" :key="index">
          <path :d="path" :class="{ visited: job && last(from) && last(to), back: from === 'critic' }" />
          <path
            v-if="
              (!job && index !== 9) ||
              (active === to &&
                (from !== 'critic' || last('critic')) &&
                (from !== 'author' || !last('critic')) &&
                last(from))
            "
            :d="path"
            class="travel"
            :class="{ 'travel-alarm': isAlarm && active === to }"
          />
        </g>
      </svg>
      <button
        v-for="n in nodes"
        :key="n.id"
        :aria-pressed="active === n.id"
        :style="{ left: n.x + '%', top: n.y + '%' }"
        :class="[last(n.id)?.status, { chosen: active === n.id, tool: n.kind === 'TOOL' }]"
        @click="inspect(n.id)"
      >
        <span class="node-dot" aria-hidden="true"></span>
        <component :is="n.icon" :size="18" />
        <b>{{ n.label }}</b>
      </button>
    </div>
    <div v-if="!live && markers.length > 1" class="markers">
      <span>关键事件</span>
      <button
        v-for="m in markers"
        :key="m.index"
        :class="{ alarm: m.alert, selected: step === m.index }"
        @click="jump(m.index)"
      >
        {{ m.label }}
      </button>
    </div>
    <div class="caption" :class="{ alarm: isAlarm }">
      <strong>{{ node?.label || '系统' }}</strong>
      <span v-if="job">{{ event?.message || '这一步还没有记录' }}</span>
      <span v-else>{{ node?.id === 'relation' && preset ? examples[preset] : node?.tip }}</span>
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
  container-type: inline-size;
  position: relative;
  min-width: 0;
  margin-bottom: 18px;
  padding: 18px 22px 16px;
  color: var(--deep-ink);
  background:
    radial-gradient(ellipse 75% 65% at 50% 42%, rgb(34 118 96 / 44%), transparent 70%),
    radial-gradient(ellipse 46% 52% at 88% 10%, rgb(86 215 232 / 14%), transparent 65%),
    linear-gradient(148deg, #061714 0%, #09221d 52%, #061411 100%);
  border: 1px solid rgb(75 232 176 / 22%);
  border-radius: var(--radius-lg);
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 8%),
    0 18px 40px -18px rgb(4 22 18 / 52%);
  overflow: hidden;
  transition:
    border-color 0.35s var(--ease),
    background 0.35s var(--ease);
}

.flow-map.alarming {
  background:
    radial-gradient(ellipse 72% 62% at 58% 42%, rgb(168 62 46 / 32%), transparent 70%),
    radial-gradient(ellipse 46% 52% at 15% 15%, rgb(34 118 96 / 28%), transparent 65%),
    linear-gradient(148deg, #121011 0%, #171516 52%, #091614 100%);
  border-color: rgb(255 138 115 / 32%);
}

/* 精密坐标网格底纹 */
.flow-map::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgb(75 232 176 / 6%) 1px, transparent 1px),
    linear-gradient(90deg, rgb(75 232 176 / 6%) 1px, transparent 1px);
  background-size: 26px 26px;
  mask-image: radial-gradient(ellipse 78% 72% at 50% 50%, #000 28%, transparent 80%);
  pointer-events: none;
}

.flow-map::after {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 1px;
  background: linear-gradient(90deg, transparent 8%, rgb(120 250 202 / 48%) 50%, transparent 92%);
  pointer-events: none;
}

.flow-map.alarming::after {
  background: linear-gradient(90deg, transparent 8%, rgb(255 148 122 / 52%) 50%, transparent 92%);
}

.flow-map.preview {
  margin: 0;
  padding: 20px 22px 18px;
}

header,
header strong,
.controls,
.controls button,
.caption,
.scrub {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 9px;
}

header,
.scrub {
  justify-content: space-between;
  font-size: var(--text-xs);
  color: var(--deep-ink-2);
}

header strong {
  font-size: var(--text-md);
  font-weight: 660;
  letter-spacing: -0.012em;
  color: var(--deep-ink);
}

.head-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--deep-accent);
  background: rgb(75 232 176 / 12%);
  border: 1px solid rgb(75 232 176 / 26%);
  border-radius: 8px;
}

.preview-hint {
  padding: 3px 10px;
  font-size: 11px;
  color: var(--deep-ink-2);
  background: rgb(255 255 255 / 5%);
  border: 1px solid rgb(255 255 255 / 10%);
  border-radius: var(--radius-pill);
}

.live {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 4px 11px;
  font-weight: 600;
  color: var(--deep-accent);
  background: rgb(75 232 176 / 12%);
  border: 1px solid rgb(75 232 176 / 32%);
  border-radius: var(--radius-pill);
}

.pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--deep-accent);
  box-shadow: 0 0 0 0 rgb(75 232 176 / 70%);
  animation: radar 1.6s ease-out infinite;
}

@keyframes radar {
  0% {
    box-shadow: 0 0 0 0 rgb(75 232 176 / 65%);
  }
  70% {
    box-shadow: 0 0 0 7px rgb(75 232 176 / 0%);
  }
  100% {
    box-shadow: 0 0 0 0 rgb(75 232 176 / 0%);
  }
}

.controls {
  gap: 6px;
}

.controls button {
  gap: 6px;
  padding: 6px 11px;
  font-size: var(--text-xs);
  font-weight: 580;
  color: var(--deep-ink);
  background: rgb(255 255 255 / 6%);
  border: 1px solid rgb(255 255 255 / 14%);
  border-radius: var(--radius-sm);
  transition:
    background var(--dur) var(--ease),
    border-color var(--dur) var(--ease),
    transform var(--dur) var(--ease);
}

.controls button:hover {
  background: rgb(255 255 255 / 13%);
  border-color: rgb(75 232 176 / 40%);
  transform: translateY(-1px);
}

.controls .play-btn {
  color: #042219;
  background: linear-gradient(180deg, #74f5c7, #45ddaa);
  border-color: #a8ffe0;
}

.controls .play-btn:hover {
  background: linear-gradient(180deg, #8bfad2, #58e7b7);
  border-color: #d0ffef;
}

.graph {
  position: relative;
  z-index: 1;
  height: 198px;
  max-width: 1080px;
  margin: 6px auto 12px;
}

.preview .graph {
  height: 238px;
  margin: 12px auto 10px;
}

.graph > svg {
  width: 100%;
  height: 100%;
}

path {
  fill: none;
  stroke: rgb(75 232 176 / 18%);
  stroke-width: 1.5;
  vector-effect: non-scaling-stroke;
  transition: stroke 0.3s var(--ease);
}

.back {
  stroke: rgb(75 232 176 / 12%);
  stroke-dasharray: 2.5 5;
}

.visited {
  stroke: rgb(75 232 176 / 54%);
}

.travel {
  stroke: #b5ffdf;
  stroke-width: 2;
  stroke-dasharray: 7 21;
  filter: drop-shadow(0 0 4px rgb(75 232 176 / 80%));
  animation: travel 1.15s linear infinite;
}

.travel-alarm {
  stroke: #ffbfa9;
  filter: drop-shadow(0 0 5px rgb(255 138 115 / 85%));
}

@keyframes travel {
  to {
    stroke-dashoffset: -56;
  }
}

.graph button {
  position: absolute;
  transform: translate(-50%, -50%);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 15.8%;
  max-width: 132px;
  min-height: 48px;
  padding: 6px 10px;
  font-size: var(--text-sm);
  font-weight: 580;
  line-height: 1.25;
  color: var(--deep-ink-2);
  background: linear-gradient(180deg, rgb(17 44 38 / 92%), rgb(10 29 25 / 95%));
  border: 1px solid rgb(75 232 176 / 20%);
  border-radius: 12px;
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 9%),
    0 6px 16px -6px rgb(0 0 0 / 50%);
  transition:
    background 0.24s var(--ease),
    border-color 0.24s var(--ease),
    color 0.24s var(--ease),
    box-shadow 0.24s var(--ease),
    transform 0.24s var(--ease);
}

.graph button.tool {
  border-style: dashed;
  border-color: rgb(86 215 232 / 28%);
}

.node-dot {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgb(255 255 255 / 18%);
}

.graph button:hover {
  color: var(--deep-ink);
  background: linear-gradient(180deg, rgb(24 62 53 / 96%), rgb(14 40 34 / 96%));
  border-color: rgb(75 232 176 / 52%);
  transform: translate(-50%, calc(-50% - 1.5px));
}

.graph button.complete {
  color: #9bf7d2;
  background: linear-gradient(180deg, rgb(18 54 45 / 96%), rgb(11 36 30 / 96%));
  border-color: rgb(75 232 176 / 44%);
}

.graph button.complete .node-dot {
  background: var(--deep-accent);
  box-shadow: 0 0 6px var(--deep-accent);
}

.graph button.chosen {
  color: #032219;
  background: linear-gradient(180deg, #98fbd1 0%, #4ae4ae 100%);
  border-style: solid;
  border-color: #d6ffef;
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 65%),
    0 0 0 4px rgb(75 232 176 / 18%),
    0 0 34px rgb(75 232 176 / 38%);
}

.graph button.chosen .node-dot {
  background: #043929;
  box-shadow: none;
}

.graph button.error {
  color: #ffd3c4;
  background: linear-gradient(180deg, rgb(86 38 31 / 96%), rgb(58 24 20 / 96%));
  border-color: rgb(255 138 115 / 55%);
}

.graph button.error .node-dot {
  background: #ff8a73;
  box-shadow: 0 0 7px #ff8a73;
}

.graph button.error.chosen {
  color: #38150d;
  background: linear-gradient(180deg, #ffcab8 0%, #f78c6f 100%);
  border-style: solid;
  border-color: #ffe8e0;
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 55%),
    0 0 0 4px rgb(255 138 115 / 22%),
    0 0 34px rgb(255 138 115 / 38%);
}

.caption {
  align-items: baseline;
  gap: 10px;
  padding: 11px 14px;
  font-size: var(--text-sm);
  line-height: 1.65;
  color: var(--deep-ink);
  background: rgb(3 13 11 / 56%);
  border: 1px solid rgb(255 255 255 / 9%);
  border-radius: 10px;
  overflow-wrap: anywhere;
}

.caption strong {
  flex-shrink: 0;
  padding: 1px 8px;
  font-size: 11.5px;
  font-weight: 650;
  color: var(--deep-accent);
  background: rgb(75 232 176 / 12%);
  border: 1px solid rgb(75 232 176 / 24%);
  border-radius: var(--radius-pill);
}

.caption.alarm {
  border-color: rgb(255 138 115 / 32%);
  background: rgb(42 15 12 / 48%);
}

.caption.alarm strong {
  color: #ffbfa8;
  background: rgb(255 138 115 / 16%);
  border-color: rgb(255 138 115 / 34%);
}

.markers,
.flash {
  position: relative;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 10px 0;
  font-size: var(--text-xs);
  color: var(--deep-ink-2);
}

.markers > span {
  margin-right: 2px;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--deep-ink-3);
}

.markers button {
  padding: 4px 11px;
  font-size: var(--text-xs);
  font-weight: 540;
  color: var(--deep-ink-2);
  background: rgb(255 255 255 / 5%);
  border: 1px solid rgb(255 255 255 / 12%);
  border-radius: var(--radius-pill);
  transition:
    background var(--dur) var(--ease),
    border-color var(--dur) var(--ease),
    color var(--dur) var(--ease);
}

.markers button:hover {
  color: var(--deep-ink);
  background: rgb(255 255 255 / 11%);
  border-color: rgb(255 255 255 / 26%);
}

.markers .alarm,
.broken {
  color: #ffba9f;
}

.markers button.alarm {
  border-color: rgb(255 138 115 / 36%);
  background: rgb(255 138 115 / 10%);
}

.markers button.selected {
  color: #042219;
  font-weight: 640;
  background: var(--deep-accent);
  border-color: var(--deep-accent);
  box-shadow: 0 0 14px rgb(75 232 176 / 36%);
}

.flash {
  gap: 8px 18px;
  margin: 10px 0 4px;
  padding: 8px 14px;
  font: 600 var(--text-sm) var(--font-mono);
  background: rgb(255 122 96 / 10%);
  border: 1px solid rgb(255 138 115 / 26%);
  border-radius: 10px;
  overflow-wrap: anywhere;
}

.flash-tag {
  font-family: var(--font);
  font-size: 11.5px;
  color: var(--deep-ink-2);
}

.scrub {
  gap: 14px;
  margin-top: 12px;
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  color: var(--deep-ink-3);
}

.scrub-track {
  position: relative;
  flex: 1;
  display: flex;
  align-items: center;
  height: 16px;
}

.scrub-track::before {
  content: '';
  position: absolute;
  inset: 50% 0 auto 0;
  height: 4px;
  transform: translateY(-50%);
  background: rgb(255 255 255 / 10%);
  border-radius: var(--radius-pill);
}

.scrub-fill {
  position: absolute;
  top: 50%;
  left: 0;
  height: 4px;
  transform: translateY(-50%);
  background: linear-gradient(90deg, var(--deep-cyan), var(--deep-accent));
  border-radius: var(--radius-pill);
  pointer-events: none;
}

.scrub input {
  position: relative;
  z-index: 1;
  height: 16px;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  box-shadow: none;
  accent-color: var(--deep-accent);
  cursor: pointer;
}

/* 中等宽度：节点改竖排 */
@container (max-width: 760px) {
  .graph {
    height: 214px;
  }

  .graph button {
    flex-direction: column;
    gap: 5px;
    min-height: 62px;
    padding: 5px 2px;
    font-size: var(--text-xs);
  }
}

/* 窄屏：缩小节点并允许换行 */
@container (max-width: 450px) {
  .graph {
    height: 208px;
  }

  .graph button {
    width: 18.4%;
    max-width: 72px;
    min-height: 58px;
    gap: 4px;
    padding: 4px 1px;
    font-size: var(--text-2xs);
    line-height: 1.25;
    overflow-wrap: anywhere;
  }

  .graph button svg {
    width: 15px;
    height: 15px;
  }

  .markers {
    gap: 4px;
  }

  .markers > span {
    display: none;
  }

  .markers button {
    padding: 3px 8px;
  }

  .flash {
    gap: 6px;
    font-size: var(--text-xs);
  }

  .caption {
    display: block;
  }

  .caption strong {
    display: inline-block;
    margin-bottom: 4px;
  }

  header strong {
    font-size: var(--text-sm);
  }

  .controls {
    gap: 4px;
  }

  .controls button {
    padding: 6px 8px;
  }

  .scrub {
    gap: 8px;
    font-size: var(--text-2xs);
  }
}

@media (max-width: 740px) {
  .flow-map,
  .flow-map.preview {
    padding: 14px 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .travel,
  .pulse {
    animation: none;
  }
}
</style>

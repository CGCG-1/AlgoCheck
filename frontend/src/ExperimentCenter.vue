<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import {
  Play,
  Download,
  ChevronRight,
  ChartColumn,
  GitCompareArrows,
  ArrowUpRight,
  Check,
  LoaderCircle,
  CircleCheck,
  Info,
} from 'lucide-vue-next'
import RelationProof from './RelationProof.vue'
import RunComparison from './RunComparison.vue'
const comparing = ref(false)
type Row = Record<string, any>
const props = defineProps<{ api: (path: string, init?: RequestInit) => Promise<any>; busy: boolean }>()
const emit = defineEmits<{ challenge: [] }>()
const tasks = [
  ['pairs', '漏掉等号', '双指针'],
  ['shared', '双解丢失负号', '同源故障'],
  ['subarray', '误选空数组', '动态规划'],
  ['unique', '窗口左界回退', '滑动窗口'],
]
const methods = [
  ['仅样例', '运行题目给出的样例，核对两份程序的输出与样例答案。'],
  ['加入双解对拍', '增加边界和随机输入，比较两份程序算出的结果。'],
  ['再加入变形测试', '检查输入变换前后的结果，找出两份程序共同犯的错。'],
]
const selected = ref(tasks.map((t) => t[0])),
  seed = ref(42),
  count = ref(20),
  error = ref(''),
  pending = ref(false)
const history = ref<Row[]>([]),
  run = ref<Row>(),
  chosen = ref(-1)
const running = computed(() => ['queued', 'running'].includes(run.value?.status))
const done = computed(() => run.value?.status === 'passed')
const controls = computed(() => new Set(selected.value.map((id) => (id === 'shared' ? 'pairs' : id))).size)
const changed = computed(() => {
  const req = run.value?.request
  return (
    req &&
    (req.seed !== seed.value ||
      req.count !== count.value ||
      selected.value.length !== req.tasks.length ||
      selected.value.some((id) => !req.tasks.includes(id)))
  )
})
function restore() {
  const req = run.value?.request
  if (!req) return
  seed.value = req.seed
  count.value = req.count
  selected.value = [...req.tasks]
}
const chart = ref<HTMLElement>()
const openedComparison = ref(false)
function switchView(next: boolean) {
  if (next) openedComparison.value = true
  comparing.value = next
}
const detail = computed<Row | undefined>(() => {
  if (chosen.value >= 0) return run.value?.rows[chosen.value]
  if (!done.value || chosen.value === -2) return
  return run.value?.rows.find((r: Row) => r.flags[2] && !r.flags[1]) || run.value?.rows[0]
})
function expand(index: number) {
  chosen.value = run.value?.rows[index] === detail.value ? -2 : index
}
const proof = computed(() => detail.value?.relations.find((r: Row) => r.relation.violations.length))
const first = computed(() => detail.value?.differences[0] ?? detail.value?.sample)
const finished = computed(() => run.value?.rows.length || 0)
const gain = computed(() => run.value?.summary[2]?.hits - run.value?.summary[1]?.hits)
let timer: ReturnType<typeof setTimeout> | undefined,
  stamp = 0
async function load(id?: string, refresh = false) {
  const token = ++stamp
  clearTimeout(timer)
  error.value = ''
  if (!refresh) {
    pending.value = true
    chosen.value = -1
  }
  try {
    if (!refresh) {
      const entries = await props.api('/experiments')
      if (token !== stamp) return
      history.value = entries
      id = id || history.value[0]?.id
    }
    if (!id) return
    const result = await props.api('/experiments/' + encodeURIComponent(id))
    if (token !== stamp) return
    run.value = result
    if (!refresh) restore()
    if (running.value) timer = setTimeout(() => load(id, true), 1200)
  } catch (e: any) {
    if (token === stamp) error.value = e.message
  } finally {
    if (token === stamp) pending.value = false
  }
}
async function launch() {
  if (pending.value || running.value || props.busy || !selected.value.length) return
  const token = ++stamp
  pending.value = true
  error.value = ''
  try {
    const res = await props.api('/experiments', {
      method: 'POST',
      body: JSON.stringify({ tasks: selected.value, seed: seed.value, count: count.value }),
    })
    if (token !== stamp) return
    await load(res.id)
    await nextTick()
    if (!comparing.value && chart.value && chart.value.getBoundingClientRect().top > window.innerHeight * 0.6)
      chart.value.scrollIntoView({ block: 'start' })
  } catch (e: any) {
    if (token !== stamp) return
    error.value = e.message
    pending.value = false
  }
}
onMounted(() => load())
onUnmounted(() => {
  stamp++
  clearTimeout(timer)
})
</script>
<template>
  <div class="page-heading">
    <div>
      <h1>实验中心</h1>
      <p class="page-sub">
        {{
          comparing
            ? '对照已完成任务的测试结果、修复过程和运行开销。'
            : '比较三种测试方法在同一批程序上的检出率和误报数。'
        }}
      </p>
    </div>
    <button
      v-if="!comparing"
      class="secondary-button"
      :disabled="busy || running || pending"
      @click="emit('challenge')"
    >
      运行变形测试示例 <ArrowUpRight :size="16" />
    </button>
  </div>
  <div class="compare-tabs" role="group" aria-label="实验视图">
    <button :aria-pressed="!comparing" @click="switchView(false)">
      <ChartColumn :size="16" />测试方法对比
    </button>
    <button :aria-pressed="comparing" @click="switchView(true)">
      <GitCompareArrows :size="16" />历史任务对照
    </button>
  </div>
  <RunComparison v-if="openedComparison" v-show="comparing" :api="api" />
  <div v-show="!comparing" class="lab">
    <form class="panel config" @submit.prevent="launch">
      <fieldset :disabled="pending || running" aria-label="实验设置">
        <div class="row">
          <h2>选择错误类型</h2>
          <button
            class="text-link"
            type="button"
            @click="selected = selected.length === tasks.length ? [] : tasks.map((t) => t[0])"
          >
            {{ selected.length === tasks.length ? '清空' : '全选' }}
          </button>
        </div>
        <p>使用内置程序，无需调用模型。</p>
        <div class="choices">
          <label
            v-for="[id, title, tag] in tasks"
            :key="id"
            class="choice"
            :class="{ on: selected.includes(id) }"
          >
            <input type="checkbox" v-model="selected" :value="id" />{{ title }}<small>{{ tag }}</small>
          </label>
        </div>
        <div class="fields">
          <label
            >随机种子<input type="number" v-model.number="seed" required min="0" max="2147483647"
          /></label>
          <label>每题用例数<input type="number" v-model.number="count" required min="10" max="60" /></label>
        </div>
        <p class="selection" aria-live="polite">
          {{
            selected.length
              ? '共 ' + selected.length + ' 组错误程序，' + controls + ' 组正确对照'
              : '至少选择一种错误类型'
          }}
        </p>
        <button class="primary-button full" :disabled="!selected.length || busy || running || pending">
          <LoaderCircle class="spin" v-if="running || pending" :size="16" /><Play v-else :size="16" />
          {{ running ? '实验运行中' : '运行对比实验' }}
        </button>
      </fieldset>
      <p v-if="busy">工作台任务结束后即可开始实验。</p>
      <div v-if="history.length" class="saved">
        <label
          >实验记录
          <select
            :disabled="pending || running"
            :value="run?.id"
            @change="load(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="item in history" :value="item.id" :key="item.id">
              {{ new Date(item.created_at).toLocaleString('zh-CN', { hour12: false }) }} ·
              {{ item.request.tasks.length }} 种错误
            </option>
          </select>
        </label>
      </div>
    </form>
    <div class="results">
      <div role="alert" v-if="error" class="alert error-alert">
        {{ error }}<button type="button" class="text-link" @click="load()">刷新</button>
      </div>
      <section ref="chart" class="panel chart" aria-labelledby="lab-title">
        <div class="row chart-head">
          <h2 id="lab-title">{{ run ? '故障检出率' : '三种检错方法' }}</h2>
          <span v-if="run" role="status" class="status" :class="{ ok: done }">
            <CircleCheck v-if="done" :size="15" />
            {{ running ? '执行中' : done ? '已完成' : run.stage }}
          </span>
        </div>
        <div v-if="changed" class="notice" role="status">
          <span>设置已更改，当前显示上次的结果。</span>
          <button type="button" class="text-link" @click="restore">还原设置</button>
        </div>
        <div v-if="running && run" class="progress">
          <div class="row">
            <span>{{ run.stage === 'queued' ? '等待执行' : run.stage }}</span
            >{{ finished }} / {{ run.schedule.length }} 组
          </div>
          <progress aria-label="实验进度" :max="run.schedule.length" :value="finished" />
        </div>
        <template v-if="run?.summary.length">
          <p>检出率按错误程序统计。正确程序被判为有错，记为一次误报。</p>
          <div class="arms" role="table" aria-label="三种方法的检出率和误报">
            <div class="arm head" role="row">
              <span role="columnheader">测试方法</span>
              <span role="columnheader">检出率</span>
              <span role="columnheader">检出</span>
              <span role="columnheader">误报</span>
            </div>
            <div class="arm" v-for="arm in run.summary" :key="arm.name" role="row">
              <span role="rowheader">{{ arm.name }}</span>
              <div class="measure" role="cell">
                <div class="bar"><i :style="{ width: (arm.hits / arm.faults) * 100 + '%' }"></i></div>
                <strong>{{ Math.round((arm.hits / arm.faults) * 100) }}%</strong>
              </div>
              <span role="cell">{{ arm.hits }}/{{ arm.faults }}</span>
              <span role="cell" :class="{ miss: arm.false_alarms }">{{
                arm.controls ? arm.false_alarms + '/' + arm.controls : '待测'
              }}</span>
            </div>
          </div>
          <div class="row chart-foot">
            <b>{{
              done
                ? gain
                  ? '变形测试额外检出 ' + gain + ' 组错误'
                  : '变形测试没有发现新错误'
                : '当前批次统计'
            }}</b>
            <span
              >种子 {{ run.request.seed }} · 执行 {{ run.executions }} 次{{
                done ? ' · ' + run.seconds + ' 秒' : ''
              }}</span
            >
          </div>
        </template>
        <div v-else-if="!run" class="methods">
          <div v-for="([name, desc], i) in methods" class="method" :key="name">
            <svg
              viewBox="0 0 108 72"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linejoin="round"
              stroke-linecap="round"
              aria-hidden="true"
            >
              <g v-if="i === 0">
                <rect x="39" y="13" width="43" height="50" rx="5" class="shadow" />
                <rect x="28" y="7" width="43" height="50" rx="5" class="paper" />
                <path d="M37 18h14M37 26h24M37 34h19M37 42h8" />
                <circle cx="69" cy="50" r="13" class="solid" />
                <path d="m63 50 4 4 8-8" stroke="var(--surface)" />
              </g>
              <g v-else-if="i === 1">
                <rect x="8" y="21" width="28" height="31" rx="5" class="shadow" />
                <rect x="72" y="21" width="28" height="31" rx="5" class="paper" />
                <path
                  d="M16 17Q20 9 28 9H76Q84 9 87 17M80 15l7 2 1-7M89 56Q85 64 77 64H28Q20 64 17 56M24 58l-7-2-1 7"
                />
                <path d="M20 32l-5 5 5 5M24 32l5 5-5 5M80 32h12M80 37h12M80 42h7" />
                <circle cx="54" cy="37" r="11" class="solid" />
                <path d="M49 34h10M49 40h10" stroke="var(--surface)" />
              </g>
              <g v-else>
                <rect x="20" y="9" width="54" height="18" rx="4" class="paper" />
                <rect x="20" y="45" width="54" height="18" rx="4" class="shadow" />
                <path
                  d="M38 9v18M56 9v18M38 45v18M56 45v18M80 18h4a7 7 0 017 7v22a7 7 0 01-7 7h-4l5-5m-5 5 5 5"
                />
                <path d="M29 15v6m15-3h6m12-2 6 5m-6 0 6-5M26 52l6 5m-6 0 6-5m12 3h6m15-3v6" />
                <circle cx="47" cy="36" r="10" class="solid" />
                <path d="M42 36h10m-4-4 4 4-4 4" stroke="var(--surface)" />
              </g>
            </svg>
            <div>
              <h3>{{ name }}</h3>
              <p>{{ desc }}</p>
            </div>
          </div>
          <div class="key">
            <Info :size="16" />
            <p>同一道题共用一组正确程序作为对照。运行后可查看每种方法的检出率、误报数和具体用例。</p>
          </div>
        </div>
      </section>
      <p v-if="run?.error" class="alert error-alert">{{ run.error }}</p>
      <section class="panel table-card" v-if="finished && run">
        <div class="row table-head">
          <h2>各题结果</h2>
          <div v-if="done">
            <a
              v-for="fmt in ['csv', 'json']"
              :key="fmt"
              :href="'/api/experiments/' + run.id + '/export?fmt=' + fmt"
            >
              <Download :size="13" />{{ fmt.toUpperCase() }}
            </a>
          </div>
        </div>
        <p>对拍和变形测试共用 {{ run.summary[1].inputs }} 组输入。展开查看详情。</p>
        <div class="matrix head">
          <span>错误与对照</span><span>仅样例</span><span>＋对拍</span><span>＋变形</span>
        </div>
        <template v-for="(row, i) in run.rows" :key="i">
          <button
            type="button"
            class="matrix"
            :aria-pressed="row === detail"
            :aria-expanded="row === detail"
            @click="expand(Number(i))"
          >
            <span class="case-name">
              <ChevronRight :size="14" /><span
                >{{ row.label }}<small>{{ row.title }}</small></span
              >
            </span>
            <span v-for="(flag, j) in row.flags" :key="j">
              <span class="method-name">{{ methods[Number(j)][0] }}</span>
              <em class="cell-pill" :class="{ miss: flag === row.control, control: row.control && !flag }">
                <Check v-if="flag !== row.control" :size="13" />{{
                  row.control ? (flag ? '误报' : '通过') : flag ? '检出' : '漏检'
                }}
              </em>
            </span>
          </button>
          <div class="explainer" v-if="detail && row === detail">
            <p>
              共 {{ detail.inputs }} 组输入，{{ detail.differences.length }} 组输出不同，{{
                detail.broken
              }}
              对输入未通过变形测试。
            </p>
            <div v-if="detail.differences.length || !proof" class="evidence">
              <div>
                <small>{{ detail.differences.length ? '首个分歧' : '样例' }}输入</small>
                <pre>{{ first.trim() || '（空串）' }}</pre>
              </div>
              <div>
                <small>待检输出</small>
                <pre>{{ detail.outputs[first].candidate.stdout.trim() }}</pre>
              </div>
              <div>
                <small>参考输出</small>
                <pre>{{ detail.outputs[first].reference.stdout.trim() }}</pre>
              </div>
            </div>
            <RelationProof v-if="proof" :row="proof" />
          </div>
        </template>
      </section>
    </div>
  </div>
</template>
<style scoped>
.compare-tabs,
.row,
.choice,
.key,
.cell-pill,
.case-name,
.status,
.notice,
.compare-tabs button,
.table-head a {
  display: flex;
  align-items: center;
  gap: 8px;
}
.compare-tabs {
  margin-bottom: 22px;
  gap: 28px;
  border-bottom: 1px solid var(--border);
}
.compare-tabs button {
  padding: 7px 2px 13px;
  color: var(--ink-3);
  font-weight: 550;
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
}
.compare-tabs button[aria-pressed='true'],
.compare-tabs button:hover {
  color: var(--brand);
}
.compare-tabs button[aria-pressed='true'] {
  border-color: currentColor;
}
.lab {
  display: grid;
  grid-template-columns: minmax(304px, 31%) minmax(0, 1fr);
  align-items: start;
  gap: 22px;
  font-variant-numeric: tabular-nums;
}
.results {
  min-width: 0;
  container-type: inline-size;
}
.row {
  justify-content: space-between;
  flex-wrap: wrap;
}
.lab h2 {
  font-size: 17px;
  font-weight: 650;
}
.lab p {
  line-height: 1.7;
  color: var(--ink-3);
  margin: 6px 0 0;
  font-size: 13px;
}
.config,
.chart,
.table-card {
  padding: 22px 24px;
}
.config fieldset {
  margin: 0;
  padding: 0;
  border: 0;
  min-width: 0;
}
.choices {
  display: grid;
  gap: 8px;
  margin: 18px 0 20px;
}
.choice {
  cursor: pointer;
  padding: 11px 13px;
  border-radius: 9px;
  font-size: 14px;
  gap: 10px;
  border: 1px solid var(--border);
  transition:
    background-color 0.15s,
    border-color 0.15s;
}
.choice input {
  margin: 0;
}
.choice.on {
  background: color-mix(in srgb, var(--brand-soft) 50%, var(--surface));
  border-color: var(--brand-border);
}
.choice:hover,
.choice:focus-within {
  border-color: var(--brand);
}
.choice small {
  margin-left: auto;
  font-size: 12px;
  color: var(--ink-3);
}
.fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.fields label,
.saved label {
  font-size: 13px;
  color: var(--ink-2);
  font-weight: 550;
}
.fields input,
.saved select {
  margin-top: 8px;
  font-weight: 400;
}
.saved select {
  text-overflow: ellipsis;
  font-size: 13px;
}
.lab .selection {
  margin: 18px 0 10px;
  font-size: 12px;
  text-align: center;
}
.saved {
  border-top: 1px solid var(--border);
  margin-top: 20px;
  padding-top: 16px;
}
.notice,
.key {
  align-items: center;
  padding: 12px 16px;
  font-size: 13px;
  border-radius: 9px;
}
.key {
  grid-column: 1 / -1;
  color: var(--brand);
  background: var(--surface-2);
  margin-top: 14px;
}
.key p {
  color: var(--ink-2);
  margin: 0;
}
.key svg,
.case-name svg {
  flex-shrink: 0;
}
.notice {
  justify-content: space-between;
  flex-wrap: wrap;
  margin: 12px 0;
  color: var(--warn);
  background: var(--warn-soft);
}
.methods {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: 24px;
}
.method {
  text-align: center;
}
.method h3 {
  font-size: 15px;
  margin: 20px 0 6px;
}
.method p {
  text-wrap: pretty;
  margin: 0 auto;
  max-width: 15em;
}
.method svg {
  color: var(--brand);
  display: block;
  width: 100%;
  height: 132px;
  padding: 26px 8px;
  border-radius: 12px;
  background:
    radial-gradient(var(--brand-border) 0.95px, transparent 1px) center/14px 14px,
    color-mix(in srgb, var(--brand-soft) 65%, var(--surface));
}
.method:nth-child(2) svg {
  color: var(--cyan);
  --brand-soft: var(--cyan-soft);
  --brand-border: var(--cyan-border);
}
.method:nth-child(3) svg {
  color: var(--warn);
  --brand-soft: var(--warn-soft);
  --brand-border: var(--warn-border);
}
.paper {
  fill: var(--surface);
}
.shadow {
  fill: var(--brand-border);
}
.solid {
  fill: currentColor;
}
.chart {
  scroll-margin-top: 76px;
}
.status,
.progress {
  color: var(--brand);
  font-size: 13px;
}
.status.ok {
  color: var(--success);
  gap: 5px;
}
.progress {
  margin-top: 20px;
}
.progress progress {
  height: 9px;
  margin: 8px 0 0;
  width: 100%;
  accent-color: var(--brand);
}
.arms {
  margin: 18px 0 10px;
}
.arm {
  display: grid;
  grid-template-columns: 122px minmax(0, 1fr) repeat(2, minmax(40px, 11%));
  align-items: center;
  gap: 16px;
  padding: 10px 0;
  font-size: 14px;
  font-weight: 500;
  text-align: center;
}
.arm > :first-child,
.arm > :nth-child(2) {
  text-align: left;
}
.arm.head {
  color: var(--ink-3);
  font-size: 12px;
  padding: 0 0 6px;
}
.measure {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 56px;
  gap: 8px;
  align-items: center;
}
.measure strong {
  font-size: 18px;
  text-align: right;
  font-weight: 650;
}
.bar {
  background: var(--surface-3);
  height: 14px;
  border-radius: 4px;
}
.bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--brand);
  transition: width 0.4s var(--ease);
}
.arm:nth-child(2) i {
  background: color-mix(in srgb, var(--brand) 42%, var(--surface));
}
.arm:nth-child(3) i {
  background: color-mix(in srgb, var(--brand) 72%, var(--surface));
}
.chart-foot {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  font-size: 12px;
  color: var(--ink-3);
}
.chart-foot b {
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 600;
}
.table-card {
  margin-top: 18px;
}
.table-head a {
  display: inline-flex;
  gap: 5px;
  margin-left: 6px;
  padding: 5px 9px;
  border: 1px solid var(--border);
  border-radius: 7px;
  font-size: 12px;
  font-weight: 550;
  color: var(--ink-2);
}
.table-head a:hover {
  background: var(--brand-soft);
  color: var(--brand);
}
.matrix {
  display: grid;
  align-items: center;
  grid-template-columns: minmax(0, 1.7fr) repeat(3, minmax(0, 1fr));
  width: 100%;
  padding: 10px;
  font-size: 13px;
  text-align: left;
}
.matrix > span:not(:first-child) {
  justify-self: center;
}
.method-name {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
.matrix.head {
  margin-top: 14px;
  color: var(--ink-3);
  font-size: 12px;
  background: var(--surface-2);
  border-radius: 7px;
}
button.matrix {
  border-bottom: 1px solid var(--border-subtle);
}
button.matrix:last-child {
  border-bottom: 0;
}
.cell-pill {
  gap: 4px;
  font-style: normal;
  padding: 3px 9px;
  font-size: 12px;
  font-weight: 550;
  color: var(--success);
  background: var(--success-soft);
  border-radius: 6px;
}
.cell-pill.control {
  color: var(--ink-3);
  background: transparent;
}
.miss {
  color: var(--danger);
}
.cell-pill.miss {
  background: var(--danger-soft);
  padding-inline: 17px;
}
.matrix small {
  display: block;
  margin-top: 2px;
  color: var(--ink-3);
  font-size: 12px;
  font-weight: 400;
}
.matrix[aria-pressed='true'],
button.matrix:hover {
  background: color-mix(in srgb, var(--brand-soft) 65%, var(--surface));
}
.case-name {
  gap: 6px;
  font-weight: 550;
}
.case-name svg {
  transition: transform 0.15s;
  color: var(--ink-3);
}
.matrix[aria-expanded='true'] .case-name svg {
  transform: rotate(90deg);
  color: var(--brand);
}
.explainer {
  margin-bottom: 6px;
  padding: 16px;
  background: var(--surface-2);
  border-radius: 0 0 10px 10px;
}
.explainer p {
  margin: 0 0 10px;
  color: var(--ink-2);
}
.evidence {
  display: grid;
  grid-template-columns: minmax(0, 2fr) repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.evidence:not(:last-child) {
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border);
}
.evidence > div {
  min-width: 0;
}
.evidence small {
  color: var(--ink-3);
}
.evidence pre {
  margin: 6px 0 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font: 13px/1.6 var(--font-mono);
}
@media (max-width: 1100px) {
  .lab {
    gap: 16px;
  }
  .config,
  .chart,
  .table-card {
    padding: 18px;
  }
}
@media (max-width: 920px) {
  .lab {
    grid-template-columns: minmax(0, 1fr);
  }
  .choices {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (max-width: 560px) {
  .methods {
    grid-template-columns: minmax(0, 1fr);
    margin-top: 18px;
  }
  .method {
    display: flex;
    align-items: center;
    text-align: left;
    gap: 16px;
  }
  .method svg {
    width: 84px;
    height: 78px;
    padding: 10px;
    flex-shrink: 0;
  }
  .method p {
    max-width: none;
  }
  .method h3 {
    margin: 0 0 4px;
  }
  .key {
    margin-top: 0;
  }
  .arm {
    grid-template-columns: 106px minmax(0, 1fr) repeat(2, 38px);
    gap: 6px;
    font-size: 12px;
  }
  .measure {
    grid-template-columns: minmax(0, 1fr) 44px;
    gap: 4px;
  }
  .measure strong {
    font-size: 15px;
  }
  .bar {
    height: 10px;
  }
  .matrix {
    padding-inline: 3px;
    font-size: 12px;
  }
  .cell-pill {
    padding-inline: 6px;
  }
  .cell-pill.miss {
    padding-inline: 14px;
  }
  .explainer {
    padding: 12px 8px;
  }
  .evidence {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .evidence > :first-child {
    grid-column: 1 / -1;
  }
}
@container (max-width: 430px) {
  .matrix {
    grid-template-columns: minmax(0, 1.8fr) repeat(3, minmax(0, 1fr));
  }
  .case-name {
    gap: 2px;
  }
  .cell-pill svg {
    display: none;
  }
  .cell-pill,
  .cell-pill.miss {
    padding-inline: 6px;
  }
  .matrix small {
    font-size: 11px;
  }
  .arm {
    grid-template-columns: 1fr 50px repeat(2, 40px);
    row-gap: 4px;
  }
  .arm:not(.head) {
    grid-template-rows: auto 7px;
  }
  .arm.head > :nth-child(2) {
    text-align: right;
  }
  .measure {
    display: contents;
  }
  .bar {
    grid-area: 2 / 1 / 3 / -1;
    height: 7px;
  }
}
@media (max-width: 610px) {
  .choices {
    grid-template-columns: minmax(0, 1fr);
  }
  .config,
  .chart,
  .table-card {
    padding: 16px 14px;
  }
  .compare-tabs {
    gap: 18px;
    font-size: 13px;
  }
  .compare-tabs button {
    gap: 5px;
  }
}
</style>

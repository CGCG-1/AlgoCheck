<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import {
  Play,
  Download,
  ChevronRight,
  ChartNoAxesCombined,
  ArrowUpRight,
  Check,
  LoaderCircle,
  Microscope,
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
const detail = computed<Row | undefined>(() => {
  if (chosen.value >= 0) return run.value?.rows[chosen.value]
  if (!done.value || chosen.value === -2) return
  return run.value?.rows.find((r: Row) => r.flags[2] && !r.flags[1]) || run.value?.rows[0]
})
function expand(index: number) {
  chosen.value = run.value?.rows[index] === detail.value ? -2 : index
}
const proof = computed(() => detail.value?.relations.find((r: Row) => r.relation.violations.length))
const first = computed(() => detail.value?.differences[0] || detail.value?.sample)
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
    if (!refresh) {
      seed.value = result.request.seed
      count.value = result.request.count
      selected.value = [...result.request.tasks]
    }
    if (running.value) timer = setTimeout(() => load(id, true), 1200)
  } catch (e: any) {
    if (token === stamp) error.value = e.message
  } finally {
    if (token === stamp) pending.value = false
  }
}
async function launch() {
  pending.value = true
  error.value = ''
  try {
    const res = await props.api('/experiments', {
      method: 'POST',
      body: JSON.stringify({ tasks: selected.value, seed: seed.value, count: count.value }),
    })
    await load(res.id)
  } catch (e: any) {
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
      <div class="eyebrow"><i></i>ABLATION BENCHMARK</div>
      <h1>实验中心</h1>
      <p class="page-sub">在完全一致的执行样本上对比「仅样例 → 双解对拍 → 变形测试」的故障检出率与误报率。</p>
    </div>
    <button class="secondary-button" :disabled="busy || running || pending" @click="emit('challenge')">
      运行变形测试示例 <ArrowUpRight :size="16" />
    </button>
  </div>
  <div class="segmented compare-tabs">
    <button :class="{ active: !comparing }" @click="comparing = false">测试方法对比</button>
    <button :class="{ active: comparing }" @click="comparing = true">历史任务对照</button>
  </div>
  <RunComparison v-if="comparing" :api="api" />
  <div v-show="!comparing" class="lab">
    <form class="panel config" @submit.prevent="launch">
      <h2><span class="head-badge"><Microscope :size="15" /></span>选择错误类型</h2>
      <p>每道题会另跑一份正确代码，用于检验误报。</p>
      <fieldset :disabled="pending || running">
        <label
          v-for="[id, title, tag] in tasks"
          :key="id"
          class="choice"
          :class="{ on: selected.includes(id) }"
        >
          <input type="checkbox" v-model="selected" :value="id" /><b>{{ title }}</b
          ><small>{{ tag }}</small>
        </label>
        <div class="fields">
          <label
            >随机种子<input type="number" v-model.number="seed" required min="0" max="2147483647"
          /></label>
          <label>每题用例数<input type="number" v-model.number="count" required min="10" max="60" /></label>
        </div>
        <button class="primary-button full" :disabled="!selected.length || busy || running || pending">
          <LoaderCircle class="spin" v-if="running || pending" :size="16" /><Play v-else :size="16" />{{
            running ? '实验运行中' : '运行对比实验'
          }}
        </button>
      </fieldset>
      <p v-if="busy">工作台任务结束后就可以开始实验。</p>
      <div v-if="history.length" class="saved">
        <label
          >实验记录<select
            :disabled="pending"
            :value="run?.id"
            @change="load(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="item in history" :value="item.id" :key="item.id">
              {{ new Date(item.created_at).toLocaleString('zh-CN', { hour12: false }) }} ·
              {{ item.request.tasks.length }} 个故障
            </option>
          </select></label
        >
      </div>
    </form>
    <div class="results">
      <div role="alert" v-if="error" class="alert error-alert">
        {{ error }}<button @click="load()">刷新</button>
      </div>
      <section class="chart">
        <div class="chart-head">
          <h2><span class="chart-icon"><ChartNoAxesCombined :size="16" /></span>故障检出率</h2>
          <span class="chart-status" :class="{ ok: done }">{{
            running ? '执行中' : done ? '已完成' : run?.stage || '等待实验'
          }}</span>
        </div>
        <div v-if="running" class="progress">
          {{ run?.stage }} · {{ finished }} / {{ run?.schedule.length }} 组
        </div>
        <template v-if="run?.summary.length">
          <div class="arm" v-for="(arm, i) in run.summary" :key="arm.name">
            <b>{{ arm.name }}</b>
            <div class="bar">
              <i :style="{ width: (arm.hits / arm.faults) * 100 + '%' }" :class="'a' + i"></i>
            </div>
            <strong>{{ Math.round((arm.hits / arm.faults) * 100) }}%</strong>
            <small
              >检出 {{ arm.hits }}/{{ arm.faults }}　误报
              {{ arm.controls ? arm.false_alarms + '/' + arm.controls : '待测' }}</small
            >
          </div>
          <div class="chart-foot">
            <span class="foot-gain">{{
              done
                ? gain
                  ? '变形测试多找出 ' + gain + ' 个错误'
                  : '变形测试没有发现新错误'
                : '当前批次统计'
            }}</span>
            <span class="foot-meta"
              >种子 {{ run.request.seed }} · 运行 {{ run.executions }} 次
              {{ done ? ' · ' + run.seconds + ' 秒' : '' }}</span
            >
          </div>
        </template>
        <div v-else class="empty-lab">
          <ChartNoAxesCombined :size="44" /><b>{{
            running ? '正在执行第一组程序' : '选好错误类型，点击“运行对比实验”'
          }}</b
          ><span>样例检查　→　双解对拍　→　变形测试</span>
        </div>
      </section>
      <p v-if="run?.error" class="alert error-alert">{{ run.error }}</p>
      <section class="panel table-card" v-if="finished && run">
        <div class="table-head">
          <h2>各题结果</h2>
          <div v-if="done">
            <a
              v-for="fmt in ['csv', 'json']"
              :key="fmt"
              :href="'/api/experiments/' + run.id + '/export?fmt=' + fmt"
              ><Download :size="13" /> {{ fmt.toUpperCase() }}</a
            >
          </div>
        </div>
        <p>对拍和变形测试共用 {{ run.summary[1].inputs }} 组输入。点开任意一行查看实际输出证据。</p>
        <div class="matrix head">
          <span>故障与对照</span><span>仅样例</span><span>＋对拍</span><span>＋变形</span>
        </div>
        <template v-for="(row, i) in run.rows" :key="i">
          <button
            type="button"
            class="matrix"
            :aria-pressed="row === detail"
            :aria-expanded="row === detail"
            @click="expand(Number(i))"
          >
            <span class="case-name"
              ><ChevronRight :size="14" /><span
                >{{ row.label }}<small>{{ row.title }}</small></span
              ></span
            >
            <span v-for="(flag, j) in row.flags" :key="j" :class="{ miss: flag === row.control }"
              ><em class="cell-pill" :class="{ miss: flag === row.control }"
                ><Check v-if="flag !== row.control" :size="12" />{{
                  row.control ? (flag ? '误报' : '通过') : flag ? '检出' : '漏检'
                }}</em
              ></span
            >
          </button>
          <div class="explainer" v-if="detail && row === detail">
            <p>
              共 {{ detail.inputs }} 组输入，{{ detail.differences.length }} 组输出不同，{{
                detail.broken
              }}
              对未通过变形测试。
            </p>
            <RelationProof v-if="proof" :row="proof" />
            <template v-else>
              <pre>{{ first.trim() || '（空串）' }}</pre>
              <p>
                {{ detail.differences.length ? '首个分歧' : '样例' }} · 待检输出
                {{ detail.outputs[first].candidate.stdout.trim() }}，参考输出
                {{ detail.outputs[first].reference.stdout.trim() }}
              </p></template
            >
          </div>
        </template>
      </section>
    </div>
  </div>
</template>
<style scoped>
.compare-tabs {
  max-width: 340px;
  margin-bottom: 20px;
}

.lab {
  display: grid;
  grid-template-columns: minmax(295px, 31%) minmax(0, 1fr);
  gap: 22px;
  align-items: start;
}

.lab h2,
.chart-head,
.chart-foot,
.table-head,
.choice,
.matrix > span:not(:first-child),
.table-head a {
  display: flex;
  align-items: center;
  gap: 8px;
}

.head-badge {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: 8px;
}

.lab h2 {
  font-size: var(--text-md);
  font-weight: 660;
  letter-spacing: -0.01em;
}

.lab p,
.progress {
  margin: 10px 0;
  font-size: var(--text-xs);
  line-height: 1.75;
  color: var(--ink-3);
}

.config,
.table-card {
  padding: 20px 22px;
}

.config {
  position: relative;
}

.config::before {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 3px;
  background: linear-gradient(90deg, var(--brand), var(--brand-2), transparent);
}

.config fieldset {
  min-width: 0;
  margin: 16px 0 0;
  padding: 0;
  border: none;
}

.choice {
  margin-bottom: 8px;
  padding: 11px 13px;
  font-size: var(--text-sm);
  cursor: pointer;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
  transition:
    background var(--dur) var(--ease),
    border-color var(--dur) var(--ease),
    transform var(--dur) var(--ease);
}

.choice:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.choice.on {
  background: var(--brand-soft);
  border-color: var(--brand-border);
}

.choice input {
  width: 16px;
  margin: 0;
  accent-color: var(--brand);
}

.choice b {
  font-weight: 600;
}

.choice small {
  margin-left: auto;
  padding: 1px 7px;
  font-size: 11px;
  color: var(--ink-3);
  background: var(--surface);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-pill);
}

.fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin: 20px 0 16px;
}

.fields label,
.saved {
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--ink-2);
}

.fields input,
.saved select {
  margin-top: 7px;
}

.saved {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border-subtle);
}

.chart {
  position: relative;
  padding: 22px 26px;
  color: #f2fbf7;
  background:
    radial-gradient(ellipse 74% 68% at 88% 0%, rgb(48 134 112 / 48%), transparent 68%),
    radial-gradient(ellipse 48% 54% at 10% 100%, rgb(86 215 232 / 14%), transparent 65%),
    linear-gradient(146deg, #061714 0%, #0a2520 55%, #071916 100%);
  border: 1px solid rgb(75 232 176 / 22%);
  border-radius: var(--radius-lg);
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 8%),
    0 18px 40px -18px rgb(4 22 18 / 50%);
  overflow: hidden;
}

.chart::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgb(75 232 176 / 5%) 1px, transparent 1px),
    linear-gradient(90deg, rgb(75 232 176 / 5%) 1px, transparent 1px);
  background-size: 28px 28px;
  mask-image: radial-gradient(ellipse 80% 75% at 50% 45%, #000 20%, transparent 82%);
  pointer-events: none;
}

.chart::after {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 1px;
  background: linear-gradient(90deg, transparent 8%, rgb(120 250 202 / 48%) 50%, transparent 92%);
  pointer-events: none;
}

.chart > * {
  position: relative;
  z-index: 1;
}

.chart-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--deep-accent);
  background: rgb(75 232 176 / 12%);
  border: 1px solid rgb(75 232 176 / 26%);
  border-radius: 8px;
}

.chart-head,
.chart-foot,
.table-head {
  justify-content: space-between;
  flex-wrap: wrap;
}

.chart-status {
  padding: 3px 10px;
  font-size: var(--text-xs);
  font-weight: 560;
  color: var(--deep-ink-2);
  background: rgb(255 255 255 / 6%);
  border: 1px solid rgb(255 255 255 / 12%);
  border-radius: var(--radius-pill);
}

.chart-status.ok {
  color: var(--deep-accent);
  background: rgb(75 232 176 / 12%);
  border-color: rgb(75 232 176 / 30%);
}

.foot-meta,
.progress,
.empty-lab span {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  color: var(--deep-ink-2);
}

.foot-gain {
  color: var(--deep-accent);
  font-weight: 620;
}

.chart-foot {
  margin-top: 20px;
  padding-top: 14px;
  font-size: var(--text-base);
  border-top: 1px solid rgb(255 255 255 / 10%);
}

.empty-lab {
  display: grid;
  justify-items: center;
  gap: 16px;
  padding: 44px 0;
  font-size: var(--text-sm);
  text-align: center;
}

.arm {
  display: grid;
  grid-template-columns: 132px 1fr 58px 160px;
  gap: 14px;
  align-items: center;
  margin: 22px 0;
}

.arm strong {
  font: 700 var(--text-xl) var(--font-mono);
  font-variant-numeric: tabular-nums;
  text-align: right;
  color: #f4fdf9;
}

.arm b {
  font-size: var(--text-sm);
  font-weight: 560;
  color: var(--deep-ink);
}

.arm small {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
  text-align: right;
  color: var(--deep-ink-2);
}

.bar {
  height: 12px;
  background: rgb(255 255 255 / 8%);
  border: 1px solid rgb(255 255 255 / 7%);
  border-radius: var(--radius-pill);
  overflow: hidden;
}

.bar i {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #6b88a8, #95b5d4);
  border-radius: var(--radius-pill);
  transform-origin: left;
  transition: width 0.55s var(--ease);
  animation: reveal 0.45s var(--ease);
}

.bar .a1 {
  background: linear-gradient(90deg, #1ea884, #4ce0b3);
  box-shadow: 0 0 12px rgb(76 224 179 / 40%);
}

.bar .a2 {
  background: linear-gradient(90deg, #45e2ae, #9ef7a8);
  box-shadow: 0 0 16px rgb(120 245 170 / 50%);
}

@keyframes reveal {
  from {
    transform: scaleX(0);
  }
}

.table-card {
  margin-top: 20px;
}

.table-head a {
  display: inline-flex;
  margin-left: 6px;
  padding: 6px 11px;
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--ink-2);
  background: var(--surface-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  transition:
    background var(--dur) var(--ease),
    border-color var(--dur) var(--ease),
    color var(--dur) var(--ease);
}

.table-head a:hover {
  color: var(--brand);
  background: var(--brand-soft);
  border-color: var(--brand-border);
}

.matrix {
  display: grid;
  grid-template-columns: 1.6fr repeat(3, minmax(0, 1fr));
  width: 100%;
  padding: 11px 12px;
  font-size: var(--text-sm);
  text-align: left;
  border-bottom: 1px solid var(--border-subtle);
  transition: background 140ms var(--ease);
}

.matrix > span:not(:first-child) {
  justify-content: center;
  gap: 4px;
  font-weight: 580;
  color: var(--brand);
}

.cell-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-style: normal;
  padding: 2px 9px;
  font-size: 12px;
  font-weight: 600;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
}

.cell-pill.miss {
  color: var(--danger);
  background: var(--danger-soft);
  border-color: var(--danger-border);
}

.matrix.head,
.matrix.head > span {
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--ink-3);
  background: var(--surface-2);
}

.matrix.head > span:not(:first-child) {
  justify-content: center;
}

.matrix > span.miss {
  color: var(--danger);
}

.matrix small {
  display: block;
  margin-top: 2px;
  font-size: var(--text-2xs);
  color: var(--ink-3);
}

.matrix[aria-pressed='true'],
button.matrix:hover {
  background: color-mix(in srgb, var(--brand-soft) 55%, var(--surface-2));
  box-shadow: inset 3px 0 var(--brand);
}

.case-name {
  display: flex;
  align-items: center;
  gap: 7px;
  font-weight: 560;
}

.case-name svg {
  transition: transform 0.18s var(--ease);
  color: var(--ink-3);
}

.matrix[aria-expanded='true'] .case-name svg {
  transform: rotate(90deg);
  color: var(--brand);
}

.explainer {
  margin: 0 0 8px;
  padding: 16px 18px;
  font-size: var(--text-sm);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-top: 0;
  border-radius: 0 0 12px 12px;
}

.explainer p {
  margin: 6px 0;
  color: var(--ink-2);
}

.explainer pre {
  padding: 11px 13px;
  font-size: var(--text-sm);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  color: var(--code-ink);
  background: var(--code-bg);
  border: 1px solid var(--code-border);
  border-radius: 8px;
}

@media (max-width: 1250px) {
  .arm {
    grid-template-columns: 120px 1fr 56px;
    gap: 4px 12px;
    margin: 16px 0;
  }

  .arm small {
    grid-column: 2 / -1;
  }
}

@media (max-width: 1030px) {
  .lab {
    grid-template-columns: minmax(0, 1fr);
  }

  .config fieldset {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  .choice {
    margin: 0;
  }

  .fields,
  .full {
    grid-column: 1 / -1;
  }

  .fields {
    margin: 10px 0;
  }
}

@media (max-width: 570px) {
  .config fieldset {
    grid-template-columns: minmax(0, 1fr);
  }

  .table-card,
  .chart,
  .config {
    padding: 16px 14px;
  }

  .matrix {
    padding: 9px 4px;
    font-size: var(--text-xs);
  }

  .cell-pill {
    padding: 2px 6px;
    font-size: 11px;
  }

  .matrix svg {
    display: none;
  }

  .explainer {
    padding: 12px;
  }

  .arm {
    grid-template-columns: 108px 1fr 50px;
    gap: 6px;
  }

  .arm b {
    font-size: var(--text-xs);
  }

  .arm strong {
    font-size: var(--text-lg);
  }

  .arm small {
    grid-column: 1 / -1;
    text-align: left;
  }

  .chart-foot {
    font-size: var(--text-sm);
  }
}
</style>

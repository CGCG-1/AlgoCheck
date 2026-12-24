<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { ArrowUpRight, Info, CircleCheck, CircleAlert } from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{ api: (path: string) => Promise<any> }>()
const runs = ref<Row[]>([]),
  ids = ref<string[]>(['', '', '']),
  records = ref<Row[]>([]),
  error = ref(''),
  loading = ref(true),
  differentOnly = ref(false)
const names: Record<string, string> = { single: '单 Agent 自查', dual: '双解对拍', shrink: '双解与缩减' }
function provider(r: Row) {
  return r.provider === 'demo' ? '内置演示' : r.model_roles?.solver || '学校模型'
}
function label(r: Row) {
  return '#' + r.id.slice(0, 6) + '  ' + r.title + ' · ' + names[r.strategy] + ' · ' + provider(r)
}
function inputs(r: Row, phase: string) {
  return r.tests
    .filter((t: Row) => t.phase === phase)
    .map((t: Row) => t.input)
    .sort()
}
function tokens(r: Row) {
  const t = r.metrics.llm
  if (!t || r.provider === 'demo') return '—'
  return t.reported_calls === t.calls ? (t.input_tokens + t.output_tokens).toLocaleString() : '未完整上报'
}
const conditions: [string, (r: Row) => unknown][] = [
  ['验证策略', (r) => r.strategy],
  ['模型分工', (r) => r.model_roles || r.model_profile || '历史学校模型'],
  ['来源', (r) => r.provider],
  ['题目规范', (r) => r.problem],
  ['随机种子', (r) => r.seed],
  ['待检程序初版', (r) => r.original_candidate],
  ['参考程序初版', (r) => r.original_reference],
  ['首轮常规输入', (r) => inputs(r, '验证')],
  [
    '变形输入',
    (r) =>
      r.tests
        .filter((t: Row) => t.relation && t.round === 0)
        .map((t: Row) => [t.relation.source, t.input, t.relation.law]),
  ],
  ['复检输入', (r) => inputs(r, '独立复检')],
  ['每题用例数', (r) => r.request?.test_count],
  ['自动修复设置', (r) => r.request?.auto_repair],
  ['规模测试设置', (r) => !!r.request?.performance],
]
const differences = computed(() =>
  conditions
    .filter(([, fn]) => new Set(records.value.map((r) => JSON.stringify(fn(r)))).size > 1)
    .map(([k]) => k),
)
type Ratio = 'initial' | 'final' | 'holdout'
function score(record: Row, phase: Ratio) {
  const passed = record.metrics[phase + '_passed']
  const total = record.metrics[phase + '_total']
  return total && passed != null ? passed + ' / ' + total : '—'
}
const metrics: [string, (r: Row) => unknown, Ratio?][] = [
  ['策略', (r) => names[r.strategy]],
  ['求解模型', provider],
  ['随机种子', (r) => r.seed],
  ['首轮通过', (r) => score(r, 'initial'), 'initial'],
  ['最终通过', (r) => score(r, 'final'), 'final'],
  ['独立复检', (r) => score(r, 'holdout'), 'holdout'],
  ['修复轮数', (r) => r.metrics.repair_rounds],
  ['反例规模', (r) => (r.shrinks.length ? r.shrinks[0].size + ' → ' + r.shrinks.at(-1).size : '—')],
  ['程序执行次数', (r) => r.metrics.executions],
  ['验证用时（秒）', (r) => r.metrics.validation_seconds ?? r.metrics.seconds],
  ['规模测试用时（秒）', (r) => r.metrics.performance_seconds ?? '—'],
  ['模型调用次数', (r) => r.metrics.llm?.calls],
  ['验证 Token', tokens],
]
const visibleMetrics = computed(() =>
  metrics
    .map(([name, fn, phase]) => {
      const values = records.value.map((r) => fn(r) ?? '—')
      return { name, values, phase, differs: new Set(values).size > 1 }
    })
    .filter((row) => !differentOnly.value || row.differs),
)
let token = 0
watch(
  ids,
  async () => {
    const seq = ++token
    loading.value = true
    error.value = ''
    records.value = []
    try {
      const result = await Promise.all(
        ids.value.filter(Boolean).map((id) => props.api('/jobs/' + encodeURIComponent(id))),
      )
      if (seq === token) records.value = result
    } catch (e: any) {
      if (seq === token) error.value = e.message
    } finally {
      if (seq === token) loading.value = false
    }
  },
  { deep: true },
)
onMounted(async () => {
  try {
    const data = await props.api('/jobs')
    runs.value = data.filter((r: Row) => ['passed', 'needs_review'].includes(r.status))
    const a = runs.value[0]
    if (!a) {
      loading.value = false
      return
    }
    const b = runs.value.find(
      (r) =>
        r.id !== a.id &&
        r.title === a.title &&
        r.provider === a.provider &&
        r.metrics?.repair_rounds !== a.metrics?.repair_rounds,
    )
    const sameTitle = runs.value.find((r) => r.id !== a.id && r.title === a.title)
    ids.value = [a.id, b?.id || sameTitle?.id || runs.value[1]?.id || '', '']
  } catch (e: any) {
    error.value = e.message
    loading.value = false
  }
})
</script>
<template>
  <section class="panel comparison">
    <div class="heading">
      <h2>选择任务</h2>
      <p>从最近 50 条记录中选择 2 至 3 条</p>
    </div>
    <div class="pickers">
      <label v-for="(id, i) in ids" :key="i">
        任务 {{ i + 1 }} <span v-if="i === 2">可选</span>
        <select v-model="ids[i]" :disabled="!runs.length">
          <option value="">选择记录</option>
          <option v-for="r in runs" :key="r.id" :value="r.id" :disabled="id !== r.id && ids.includes(r.id)">
            {{ label(r) }}
          </option>
        </select>
      </label>
    </div>
    <p v-if="error" role="alert" class="alert error-alert">{{ error }}</p>
    <p v-else-if="loading" role="status">正在读取任务…</p>
    <p v-else-if="records.length < 2" role="status">
      {{ runs.length < 2 ? '至少完成两次验证后，就能在这里对照结果。' : '请选择至少两条不同记录。' }}
    </p>
    <template v-else>
      <div class="summary">
        <p v-if="differences.length" class="differences">
          <Info :size="16" />
          <span><strong>条件不同</strong>{{ differences.join('、') }}</span>
        </p>
        <p v-else class="matched"><CircleCheck :size="16" />各项对照条件一致</p>
        <label class="toggle"><input v-model="differentOnly" type="checkbox" />只看不同项</label>
      </div>
      <div class="compare-table" tabindex="0" role="region" aria-label="任务对照表">
        <table aria-label="任务指标" :style="{ '--columns': records.length }">
          <thead>
            <tr>
              <th scope="col" class="metric-key">对照项</th>
              <th v-for="r in records" :key="r.id" scope="col">
                <a
                  :href="'?job=' + r.id"
                  target="_blank"
                  rel="noopener"
                  :aria-label="'查看' + r.title + '，编号' + r.id.slice(0, 6) + '，新标签页打开'"
                >
                  <span>任务 {{ ids.indexOf(r.id) + 1 }}</span
                  ><span class="mono">#{{ r.id.slice(0, 6) }}</span
                  ><ArrowUpRight :size="14" />
                </a>
                <span class="title">{{ r.title }}</span>
                <span class="state" :class="{ pass: r.status === 'passed' }">
                  <CircleCheck v-if="r.status === 'passed'" :size="13" /><CircleAlert v-else :size="13" />
                  {{ r.status === 'passed' ? '测试通过' : '未通过' }}
                </span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in visibleMetrics" :key="row.name">
              <th scope="row" class="metric-key">{{ row.name }}</th>
              <td v-for="(value, i) in row.values" :key="records[i].id">
                {{ value }}
                <progress
                  v-if="row.phase && value !== '—'"
                  aria-hidden="true"
                  :max="records[i].metrics[row.phase + '_total']"
                  :value="records[i].metrics[row.phase + '_passed']"
                />
              </td>
            </tr>
            <tr v-if="!visibleMetrics.length">
              <td :colspan="records.length + 1">各项指标相同</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="foot-note">用时和模型用量均从确认题面后开始统计。</p>
    </template>
  </section>
</template>
<style scoped>
.comparison {
  padding: 22px 24px;
  container-type: inline-size;
}
.heading,
.summary,
.differences,
.matched,
.toggle,
th a,
.state {
  display: flex;
  align-items: center;
  gap: 8px;
}
.heading {
  flex-wrap: wrap;
  gap: 4px 12px;
}
h2 {
  font-size: 17px;
}
p {
  font-size: 13px;
  color: var(--ink-3);
  line-height: 1.7;
}
.pickers {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin: 20px 0;
  font-size: 13px;
  font-weight: 550;
  color: var(--ink-2);
}
.pickers span {
  margin-left: 5px;
  font-weight: 400;
  color: var(--ink-3);
}
select {
  margin-top: 7px;
  font-size: 13px;
  text-overflow: ellipsis;
  font-weight: 400;
}
.summary {
  justify-content: space-between;
  gap: 12px 20px;
  margin-bottom: 16px;
}
.differences,
.matched {
  color: var(--ink-2);
  align-items: baseline;
}
.differences svg,
.matched svg {
  align-self: flex-start;
  margin-top: 3px;
  color: var(--brand);
}
.matched svg {
  color: var(--success);
}
.differences strong {
  margin-right: 9px;
  font-weight: 600;
  color: var(--ink);
}
.toggle {
  font-size: 13px;
  color: var(--ink-2);
  cursor: pointer;
  flex-shrink: 0;
}
.toggle input {
  margin: 0;
}
.compare-table {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 10px;
  font-variant-numeric: tabular-nums;
}
table {
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
  min-width: 560px;
}
th,
td {
  text-align: left;
  white-space: normal;
  overflow-wrap: anywhere;
  font-family: inherit;
  font-size: 13px;
  padding: 10px 16px;
  letter-spacing: normal;
  font-weight: 400;
  color: var(--ink-2);
}
thead th {
  vertical-align: top;
  padding-block: 14px;
}
thead .metric-key {
  vertical-align: middle;
}
th a {
  width: fit-content;
  color: var(--brand);
  font-weight: 600;
  gap: 6px;
}
th a:hover {
  text-decoration: underline;
}
.title {
  display: block;
  margin: 4px 0;
  color: var(--ink);
  font-weight: 600;
}
.state {
  color: var(--danger);
  gap: 4px;
  font-size: 12px;
}
.state.pass {
  color: var(--success);
}
.metric-key {
  width: 168px;
  position: sticky;
  left: 0;
  top: auto;
  font-weight: 550;
  color: var(--ink-2);
}
tbody tr {
  cursor: default;
}
tbody th {
  background: var(--surface);
  border-bottom-color: var(--border-subtle);
}
tbody tr:last-child th {
  border-bottom: 0;
}
tbody tr:hover th,
tbody tr:hover td {
  background: var(--surface-2);
}
progress {
  width: 42%;
  height: 6px;
  border: 0;
  border-radius: 4px;
  overflow: hidden;
  margin-left: 12px;
  vertical-align: middle;
  accent-color: var(--brand-2);
}
progress::-webkit-progress-bar {
  background: var(--surface-3);
}
progress::-webkit-progress-value {
  background: var(--brand-2);
  border-radius: 4px;
}
.foot-note {
  margin-top: 14px;
  font-size: 12px;
}
@container (max-width: 680px) {
  .pickers {
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    margin: 16px 0;
  }
  .pickers label {
    display: grid;
    grid-template-columns: 62px minmax(0, 1fr);
    align-items: center;
  }
  .pickers span {
    display: none;
  }
  select {
    margin: 0;
  }
  .summary {
    flex-wrap: wrap;
  }
  .metric-key {
    width: 104px;
    border-right: 1px solid var(--border-subtle);
  }
  th,
  td {
    padding: 10px;
  }
  table {
    min-width: 0;
  }
  progress {
    display: none;
  }
  th a {
    flex-wrap: wrap;
  }
}
@container (max-width: 520px) {
  table,
  thead,
  tbody {
    display: block;
  }
  tr {
    display: grid;
    grid-template-columns: repeat(var(--columns), minmax(0, 1fr));
  }
  thead tr {
    background: var(--surface-2);
  }
  thead .metric-key,
  th a span:first-child {
    display: none;
  }
  th a,
  .state {
    justify-content: center;
    gap: 3px;
    margin-inline: auto;
  }
  th,
  td {
    padding: 6px 4px;
    text-align: center;
    font-size: 12px;
  }
  thead th {
    padding-block: 10px;
    display: flex;
    flex-direction: column;
  }
  .state {
    margin-top: auto;
  }
  th.metric-key,
  td[colspan] {
    position: static;
    grid-column: 1 / -1;
    padding: 8px 0 0;
    width: auto;
    color: var(--ink-3);
    font-weight: 400;
    border: 0;
  }
  td[colspan] {
    padding-bottom: 8px;
  }
  .title {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  td {
    font-weight: 600;
  }
}
@media (max-width: 600px) {
  .comparison {
    padding: 16px 14px;
  }
}
</style>

<script setup lang="ts">
import { computed, ref, onMounted, watch } from 'vue'
import { ArrowUpRight, GitCompareArrows, AlertTriangle } from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{ api: (path: string) => Promise<any> }>()
const runs = ref<Row[]>([]),
  ids = ref<string[]>(['', '', '']),
  records = ref<Row[]>([]),
  error = ref(''),
  loading = ref(false)
const names: Record<string, string> = { single: '单 Agent 自查', dual: '双解对拍', shrink: '双解与缩减' }
function provider(r: Row) {
  return r.provider === 'demo' ? '内置演示' : r.model_roles?.solver || '学校模型'
}
function label(r: Row) {
  return (
    provider(r) +
    ' · ' +
    names[r.strategy] +
    ' · ' +
    r.title +
    ' #' +
    r.id.slice(0, 6)
  )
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
  ['模型分工', (r) => r.model_roles || r.model_profile || '历史学校模型'],
  ['来源', (r) => r.provider],
  ['题目规范', (r) => r.problem],
  ['种子', (r) => r.seed],
  ['待检原版', (r) => r.original_candidate],
  ['参考原版', (r) => r.original_reference],
  ['首轮常规输入', (r) => inputs(r, '验证')],
  [
    '变形输入',
    (r) =>
      r.tests
        .filter((t: Row) => t.relation && t.round === 0)
        .map((t: Row) => [t.relation.source, t.input, t.relation.law]),
  ],
  ['复检输入', (r) => inputs(r, '独立复检')],
  ['自动修复设置', (r) => r.request?.auto_repair],
  ['规模测试设置', (r) => !!r.request?.performance],
]
const differences = computed(() =>
  conditions
    .filter(([, fn]) => new Set(records.value.map((r) => JSON.stringify(fn(r)))).size > 1)
    .map(([k]) => k),
)
const metrics: [string, (r: Row) => unknown][] = [
  ['策略', (r) => names[r.strategy]],
  ['求解模型', provider],
  ['随机种子', (r) => r.seed],
  ['首轮通过', (r) => r.metrics.initial_passed + ' / ' + r.metrics.initial_total],
  ['最终回归', (r) => r.metrics.final_passed + ' / ' + r.metrics.final_total],
  ['独立复检', (r) => r.metrics.holdout_passed + ' / ' + r.metrics.holdout_total],
  ['修复轮数', (r) => r.metrics.repair_rounds],
  ['缩减规模', (r) => (r.shrinks.length ? r.shrinks[0].size + ' → ' + r.shrinks.at(-1).size : '—')],
  ['正确性测试执行次数', (r) => r.metrics.executions],
  ['验证用时（秒）', (r) => r.metrics.validation_seconds ?? r.metrics.seconds],
  ['规模测试用时（秒）', (r) => r.metrics.performance_seconds ?? '—'],
  ['模型调用次数', (r) => r.metrics.llm?.calls],
  ['验证 Token', tokens],
]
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
    if (!a) return
    const b = runs.value.find(
      (r) =>
        r.id !== a.id &&
        r.title === a.title &&
        r.provider === a.provider &&
        r.metrics?.repair_rounds !== a.metrics?.repair_rounds,
    )
    ids.value = [a.id, b?.id || runs.value[1]?.id || '', '']
  } catch (e: any) {
    error.value = e.message
  }
})
</script>
<template>
  <section class="panel comparison">
    <h2><span class="cmp-icon"><GitCompareArrows :size="16" /></span>选择任务</h2>
    <p>可从最近 50 条记录中选 2 至 3 条，自动核对条件差异并并排比较指标。</p>
    <div class="pickers">
      <label v-for="(id, i) in ids" :key="i"
        >任务 {{ i + 1 }}
        <select v-model="ids[i]">
          <option value="">选择记录</option>
          <option v-for="r in runs" :key="r.id" :value="r.id" :disabled="id !== r.id && ids.includes(r.id)">
            {{ label(r) }}
          </option>
        </select></label
      >
    </div>
    <p v-if="error" role="alert" class="alert error-alert">{{ error }}</p>
    <p v-else-if="loading">正在核对输入与程序…</p>
    <p v-else-if="records.length < 2">请选择至少两条不同记录。</p>
    <template v-else>
      <p v-if="differences.length" class="differences">
        <AlertTriangle :size="15" />
        <span><strong>不同项</strong>　{{ differences.join('、') }}</span>
      </p>
      <div class="compare-table">
        <table>
          <thead>
            <tr>
              <th>对照项</th>
              <th v-for="r in records" :key="r.id">
                <a :href="'?job=' + r.id">#{{ r.id.slice(0, 6) }} <ArrowUpRight :size="13" /></a>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="[name, fn] in metrics" :key="name">
              <td class="metric-key">{{ name }}</td>
              <td class="mono" v-for="r in records" :key="r.id">{{ fn(r) ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="foot-note">用时和模型用量均不含出题阶段。</p>
    </template>
  </section>
</template>
<style scoped>
.comparison {
  position: relative;
  padding: 24px 26px;
}

.comparison::before {
  content: '';
  position: absolute;
  inset: 0 0 auto 0;
  height: 3px;
  background: linear-gradient(90deg, var(--brand), var(--brand-2), transparent);
}

h2 {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: var(--text-lg);
  font-weight: 660;
}

.cmp-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: 8px;
}

p {
  margin: 10px 0;
  font-size: var(--text-sm);
  line-height: 1.75;
  color: var(--ink-2);
}

.pickers {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 18px 0;
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--ink-2);
}

select {
  margin-top: 7px;
  font-size: var(--text-sm);
  text-overflow: ellipsis;
}

.differences {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 15px;
  font-size: var(--text-sm);
  color: var(--warn);
  background: var(--warn-soft);
  border: 1px solid var(--warn-border);
  border-radius: 10px;
}

.compare-table {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 12px;
}

th,
td {
  font-size: var(--text-sm);
  white-space: nowrap;
}

.metric-key {
  font-weight: 560;
  color: var(--ink);
}

th a {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
}

.foot-note {
  font-size: var(--text-xs);
  color: var(--ink-3);
}

@media (max-width: 800px) {
  .pickers {
    grid-template-columns: minmax(0, 1fr);
  }

  .comparison {
    padding: 16px;
  }
}
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Gauge, ChevronRight } from 'lucide-vue-next'

type Trial = { status: string; ms: number; peak_kib: number | null }
type Measurement = Trial & { n: number; kind: string; runs?: Trial[] }
type Test = { case?: { a?: number[]; s?: string } }
const props = defineProps<{
  result: { status: string; executions: number; rows: Measurement[] }
  tests: Test[]
}>()
const checked = computed(() => Math.max(0, ...props.tests.map(t => t.case?.a?.length ?? t.case?.s?.length ?? 0)))
const sizes = computed(() => [...new Set(props.result.rows.map(r => r.n))].map(n => n.toLocaleString('en-US')).join(' → '))
const states: Record<string, string> = {
  ok: '完成',
  failed: '部分异常',
  error: '测试中断',
  invalid_output: '输出格式错误',
  timeout: '超时',
  runtime_error: '运行错误',
  output_limit: '输出过长',
}
const expanded = ref(-1)
const longest = computed(() => Math.max(0, ...props.result.rows.map((r) => r.ms)))
const peak = (row: Trial) => (row.peak_kib == null ? '—' : (row.peak_kib / 1024).toFixed(2) + ' MiB')
</script>

<template>
  <section class="performance">
    <header>
      <Gauge :size="17" />
      <b>规模测试</b>
      <span :class="{ warning: result.status !== 'ok' }">
        {{ states[result.status] || result.status }} · {{ result.executions }} 次执行
      </span>
    </header>
    <p v-if="sizes">
      <span v-if="checked">对拍最大 n = {{ checked }}，</span>待检程序单独测试 n = {{ sizes }}。每组运行 3 次，取耗时中位数和内存峰值。
    </p>
    <div class="measurements">
      <table v-if="result.rows.length" aria-label="待检程序规模测试">
        <thead>
          <tr>
            <th>规模 n</th>
            <th>输入</th>
            <th>耗时</th>
            <th>峰值内存</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody v-for="(r, i) in result.rows" :key="r.n + r.kind" :class="{ open: expanded === i }">
          <tr
            :class="{ toggle: r.runs?.length }"
            @click="r.runs?.length && (expanded = expanded === i ? -1 : i)"
          >
            <th scope="row">
              <button
                v-if="r.runs?.length"
                :aria-expanded="expanded === i"
                :aria-label="'查看规模 ' + r.n + ' 的' + r.kind + '输入各次执行数据'"
              >
                <ChevronRight :size="14" />{{ r.n.toLocaleString() }}
              </button>
              <template v-else>{{ r.n.toLocaleString() }}</template>
            </th>
            <td>{{ r.kind }}</td>
            <td class="time">
              <span v-if="longest" aria-hidden="true" :style="{ width: (r.ms / longest) * 100 + '%' }"></span>
              {{ r.ms.toFixed(2) }} ms
            </td>
            <td>{{ peak(r) }}</td>
            <td :class="{ warning: r.status !== 'ok' }">{{ states[r.status] || r.status }}</td>
          </tr>
          <template v-if="expanded === i">
            <tr v-for="(trial, j) in r.runs" :key="j" class="trial">
              <th colspan="2" scope="row">第 {{ j + 1 }} 次</th>
              <td>{{ trial.ms.toFixed(2) }} ms</td>
              <td>{{ peak(trial) }}</td>
              <td :class="{ warning: trial.status !== 'ok' }">{{ states[trial.status] || trial.status }}</td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.performance {
  margin: 20px 0;
  padding-block-start: 20px;
  border-top: 1px solid var(--border);
  container-type: inline-size;
}
header {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--brand);
}
b {
  color: var(--ink);
  font-size: var(--text-md);
}
header span {
  margin-left: auto;
  font-size: var(--text-xs);
  color: var(--success);
}
p {
  margin: 7px 0 12px;
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.7;
}
.measurements {
  overflow-x: auto;
  font-variant-numeric: tabular-nums;
  border-radius: 9px;
}
table {
  width: 100%;
  border-collapse: collapse;
}
tr {
  border-bottom: 1px solid var(--border-subtle);
}
th,
td {
  white-space: nowrap;
  padding: 9px 10px;
  text-align: right;
  color: var(--ink);
  font-size: 13px;
  font-weight: 500;
  border: 0;
}
th,
tr:not(.trial) td:nth-child(2),
td:last-child {
  text-align: left;
}
thead th {
  color: var(--ink-3);
  background: var(--surface-2);
  font-size: 12px;
}
thead th:nth-child(3),
thead th:nth-child(4) {
  text-align: right;
}
tbody th {
  background: none;
}
.toggle {
  cursor: pointer;
}
button {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0;
  font-size: inherit;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
button svg {
  color: var(--ink-3);
}
.open svg {
  transform: rotate(90deg);
}
.toggle:hover,
.open {
  background: var(--surface-2);
}
.toggle:hover button,
.open button {
  color: var(--brand);
}
.time {
  position: relative;
  isolation: isolate;
}
.time span {
  position: absolute;
  inset: 18% auto 18% 0;
  background: var(--brand-soft);
  border-left: 2px solid var(--brand-border);
  border-radius: 3px;
  z-index: -1;
}
tr.trial > * {
  font-size: 12px;
  font-weight: 400;
  color: var(--ink-2);
  padding-block: 6px;
}
.trial th {
  padding-left: 25px;
}
td:last-child {
  color: var(--success);
}
.warning,
tr.trial .warning,
td.warning:last-child {
  color: var(--danger);
}
@container (width < 460px) {
  th,
  td {
    padding: 8px 4px;
    font-size: 12px;
  }
  button {
    gap: 0;
  }
  header {
    gap: 5px;
  }
  .trial th {
    padding-left: 12px;
  }
}
</style>

<script setup lang="ts">
import { Gauge } from 'lucide-vue-next'

type Measurement = { n: number; kind: string; status: string; ms: number; peak_kib: number | null }
defineProps<{ result: { status: string; executions: number; rows: Measurement[] } }>()
const states: Record<string, string> = {
  ok: '完成',
  failed: '部分异常',
  error: '测试中断',
  invalid_output: '输出格式错误',
  timeout: '超时',
  runtime_error: '运行错误',
  output_limit: '输出过长',
}
</script>

<template>
  <section class="performance">
    <header>
      <Gauge :size="18" />
      <b>规模测试</b>
      <span :class="{ warning: result.status !== 'ok' }">
        {{ states[result.status] }} · {{ result.executions }} 次执行
      </span>
    </header>
    <p>待检程序每组运行 3 次，取耗时中位数和最高内存峰值。这里不核对答案。</p>
    <div class="measurements" v-if="result.rows.length">
      <table aria-label="待检程序规模测试">
        <thead>
          <tr><th>规模 n</th><th>输入</th><th>耗时</th><th>峰值内存</th><th>状态</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in result.rows" :key="r.n + r.kind">
            <td>{{ r.n.toLocaleString() }}</td>
            <td>{{ r.kind }}</td>
            <td>{{ r.ms.toFixed(2) }} ms</td>
            <td>{{ r.peak_kib == null ? '—' : (r.peak_kib / 1024).toFixed(2) + ' MiB' }}</td>
            <td :class="{ warning: r.status !== 'ok' }">{{ states[r.status] || r.status }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.performance {
  margin-bottom: 20px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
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
span {
  margin-left: auto;
  font-size: var(--text-xs);
}
p {
  margin: 9px 0 14px;
  font-size: var(--text-sm);
  color: var(--ink-2);
  line-height: 1.7;
}
.measurements {
  overflow-x: auto;
  font-variant-numeric: tabular-nums;
}
th, td {
  white-space: nowrap;
  padding: 8px 10px;
}
th:nth-child(3), td:nth-child(3), th:nth-child(4), td:nth-child(4) {
  text-align: right;
}
.warning {
  color: var(--danger);
  font-weight: 600;
}
</style>

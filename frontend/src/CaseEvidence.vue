<script setup lang="ts">
import { computed } from 'vue'
import { testStage } from './testStage'
import { noSolutionOutput, executionLabel } from './programOutput'
import { ArrowRight, ArrowUpRight, CircleCheck } from 'lucide-vue-next'

type Row = Record<string, any>
const props = defineProps<{ row: Row; job: Row; title: string }>()
defineEmits<{ inspect: [row: Row] }>()

// A reduced input may first appear in the saved suite on the next round.
// Match the exact input, never a row number, a holdout, or a transformed case.
const comparison = computed(() => {
  const { row, job } = props
  if (job.status !== 'passed' || row.phase === '独立复检' || row.relation) return
  const repair = job.repairs.at(-1)
  if (!repair?.evidence || repair.evidence.input !== row.input || repair.evidence.relation) return
  if (row.round != null && repair.round !== row.round + 1) return
  const after = job.tests.find(
    (test: Row) =>
      test.round === repair.round &&
      test.phase !== '独立复检' &&
      !test.relation &&
      test.input === row.input &&
      test.passed,
  )
  if (!after) return
  return { after, target: repair.target, round: repair.round }
})
const roles = [
  { key: 'candidate', name: '待检程序' },
  { key: 'reference', name: '参考程序' },
]
const noSolution = computed(() => noSolutionOutput(props.job.problem?.statement ?? ''))
function meansNoSolution(r: Row) {
  return r.status === 'ok' && r.stdout.trim() === noSolution.value
}
function output(r: Row) {
  return r.status === 'ok' ? r.stdout.trim() || '无输出' : executionLabel(r.status)
}
</script>

<template>
  <section class="evidence">
    <div class="evidence-heading">
      <h2>{{ title }}</h2>
      <button class="text-link" @click="$emit('inspect', row)">
        {{ comparison ? '修复前详情' : '查看详情' }} <ArrowUpRight :size="14" />
      </button>
    </div>
    <div v-if="comparison" class="replay">
      <div class="input">
        <small>{{ row.category }} · 输入</small>
        <pre>{{ row.input.trim() || '（空字符串）' }}</pre>
      </div>
      <div class="outputs">
        <div class="col-label"><span>程序</span><span>修复前</span><span /><span>修复后</span></div>
        <div
          v-for="r in roles"
          :key="r.key"
          class="output-row"
          :class="{ target: comparison.target === r.key }"
        >
          <span>{{ r.name }}</span>
          <template v-for="(result, index) in [row[r.key], comparison.after[r.key]]" :key="index">
            <template v-if="index">
              <ArrowRight v-if="comparison.target === r.key" :size="14" /><span v-else />
            </template>
            <div class="value">
              <b v-if="meansNoSolution(result)">无解</b>
              <code>{{ output(result) }}</code>
            </div>
          </template>
        </div>
        <small v-if="row.expected != null" class="expected">
          题面期望输出　{{ String(row.expected) === noSolution ? '无解 · ' : '' }}{{ row.expected }}
        </small>
      </div>
    </div>
    <div v-if="comparison" class="rechecked">
      <span><CircleCheck :size="15" />第 {{ comparison.round }} 轮修复后，回归通过</span>
      <button class="text-link" @click="$emit('inspect', comparison.after)">
        回归详情 <ArrowUpRight :size="14" />
      </button>
    </div>
    <div v-else class="failure-grid">
      <div class="failure-input">
        <small>{{ row.category }} · 输入</small>
        <pre>{{ row.input.trim() || '（空字符串）' }}</pre>
        <span>{{ testStage(row) }}</span>
      </div>
      <div class="output-stack" :class="{ conflict: row.expected != null }">
        <div v-for="r in roles" :key="r.key">
          <span>{{ r.name }}</span>
          <div v-if="meansNoSolution(row[r.key])" class="value">
            <b>无解</b><strong>{{ output(row[r.key]) }}</strong>
          </div>
          <strong v-else :class="{ 'text-coral': row[r.key].status !== 'ok' }">{{
            output(row[r.key])
          }}</strong>
        </div>
        <div v-if="row.expected != null">
          <span>题面期望</span>
          <div v-if="String(row.expected) === noSolution" class="value">
            <b>无解</b><strong>{{ row.expected }}</strong>
          </div>
          <strong v-else>{{ row.expected }}</strong>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.evidence {
  container: evidence / inline-size;
}
.text-link {
  flex-shrink: 0;
  border: 0;
  font-size: 13px;
}
.replay {
  display: grid;
  grid-template-columns: minmax(0, 0.84fr) minmax(316px, 2fr);
  gap: 16px;
  align-items: stretch;
}
.input {
  border-radius: 14px;
  background: var(--surface-2);
  padding: 13px 15px;
}
.input small {
  color: var(--ink-3);
}
.input pre {
  margin-top: 8px;
  color: var(--ink);
  font-size: 16px;
  font-weight: 580;
  overflow: auto;
  max-height: 138px;
  line-height: 1.6;
}
.outputs {
  min-width: 0;
  align-self: center;
}
.col-label,
.output-row {
  display: grid;
  grid-template-columns: 58px minmax(0, 1fr) 16px minmax(0, 1fr);
  align-items: center;
  gap: 6px;
  padding: 9px 11px;
  line-height: 1.5;
  color: var(--ink-2);
  font-size: 13px;
}
.col-label {
  font-size: 12px;
  color: var(--ink-3);
  padding-block: 5px 8px;
}
.outputs :is(.col-label, .output-row) > :not(:first-child) {
  text-align: center;
}
.target {
  background: var(--surface-2);
  border-radius: 9px;
  color: var(--ink);
  font-weight: 600;
}
.output-row code {
  font-size: 14px;
  overflow-wrap: anywhere;
}
.output-row.target .value:first-of-type {
  color: var(--danger);
}
.output-row.target .value:last-of-type {
  color: var(--success);
}
.value b {
  display: block;
  font-weight: 600;
}
.value b + code,
.value b + strong {
  display: block;
  color: var(--ink-3);
  font-size: 12px;
  font-weight: 400;
  overflow-wrap: anywhere;
  white-space: normal;
}
.output-stack .value {
  text-align: end;
  min-width: 0;
}
.expected {
  display: block;
  color: var(--ink-2);
  padding-left: 11px;
}
.rechecked,
.rechecked span {
  display: flex;
  align-items: center;
  gap: 6px;
}
.rechecked {
  color: var(--success);
  justify-content: space-between;
  margin-top: 12px;
  font-size: 13px;
  font-weight: 550;
  flex-wrap: wrap;
}
@container evidence (width < 490px) {
  .replay {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .input {
    display: flex;
    gap: 12px;
  }
  .input pre {
    margin: 0;
    font-size: 14px;
  }
  .input small {
    flex-shrink: 0;
  }
  .col-label,
  .output-row {
    padding-inline: 4px;
    gap: 2px;
    grid-template-columns: 52px minmax(0, 1fr) 14px minmax(0, 1fr);
    font-size: 12px;
  }
  .output-row code {
    font-size: 12px;
  }
  .rechecked,
  .text-link {
    font-size: 12px;
  }
  .rechecked {
    margin-top: 6px;
  }
}
@media (max-width: 760px) {
  .output-stack:not(.conflict) .value {
    text-align: start;
  }
}
</style>

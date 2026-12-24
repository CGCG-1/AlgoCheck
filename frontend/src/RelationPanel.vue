<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChevronLeft, ChevronRight, Layers3 } from 'lucide-vue-next'
import type { Example } from './demoExamples'
import RelationProof from './RelationProof.vue'

type Row = Record<string, any>
const props = defineProps<{ job: Row; preferred?: Pick<Example, 'name' | 'source'> }>()
const records = computed<Row[]>(() => props.job.tests.filter((t: Row) => t.relation))
const ruleCount = computed(() => new Set(records.value.map((r) => r.relation.name)).size)
const rounds = computed(() => {
  const grouped = new Map<number, Row[]>()
  for (const test of records.value) {
    if (!grouped.has(test.round)) grouped.set(test.round, [])
    grouped.get(test.round)!.push(test)
  }
  return Array.from(grouped, ([round, rows]) => ({
    round,
    rows,
    passed: rows.filter((r) => r.passed).length,
    first: rows.find((r) => !r.passed) || rows[0],
  }))
})
// Use the row number rather than object identity: polling replaces the job object.
const chosen = ref(-1)
const selected = computed(
  () =>
    records.value[chosen.value] ||
    records.value.find(
      (r) =>
        props.preferred &&
        r.relation.name === props.preferred.name &&
        r.relation.source.trim() === props.preferred.source,
    ) ||
    records.value.find((r) => !r.passed) ||
    records.value[0],
)
const current = computed(() => rounds.value.find((r) => r.round === selected.value?.round)!)
function selectRound(round: (typeof rounds.value)[number]) {
  const { name, source } = selected.value.relation
  const match = round.rows.find((r) => r.relation.name === name && r.relation.source === source)
  chosen.value = records.value.indexOf(match || round.first)
}
const index = computed({
  get: () => current.value.rows.indexOf(selected.value),
  set: (n: number) => {
    chosen.value = records.value.indexOf(current.value.rows[n])
  },
})
</script>

<template>
  <section class="relations" v-if="records.length">
    <div class="rel-title">
      <Layers3 :size="17" /><b>变形测试</b>
      <span>
        {{ ruleCount }} 条规则
        <template v-if="rounds.length === 1">
          ·
          <span :class="{ miss: current.passed !== current.rows.length }"
            >{{ current.passed }}/{{ current.rows.length }} 通过</span
          >
        </template>
      </span>
    </div>
    <div v-if="job.relation_check" class="audit">
      <p v-if="job.relation_check.reason">Tester 推荐理由 · {{ job.relation_check.reason }}</p>
      <p>{{ job.relation_check.message }}</p>
    </div>
    <div v-if="rounds.length > 1" class="rounds" role="group" aria-label="变形测试轮次">
      <button
        v-for="r in rounds"
        :key="r.round"
        :aria-pressed="r.round === selected.round"
        :class="{ active: r.round === selected.round, miss: r.passed < r.rows.length }"
        @click="selectRound(r)"
      >
        {{ r.round ? '回归 ' + r.round : '首轮' }}
        <span>{{ r.passed }}/{{ r.rows.length }} 通过</span>
      </button>
    </div>
    <div class="selector">
      <select v-model="index" aria-label="选择变形证据">
        <option v-for="(r, i) in current.rows" :value="i" :key="i">
          第 {{ i + 1 }} 对 · {{ r.relation.name }} · {{ r.passed ? '通过' : '未通过' }}
        </option>
      </select>
      <div v-if="current.rows.length > 1" class="arrows">
        <button :disabled="index === 0" aria-label="上一对输入" title="上一对输入" @click="index--">
          <ChevronLeft :size="16" />
        </button>
        <button
          :disabled="index === current.rows.length - 1"
          aria-label="下一对输入"
          title="下一对输入"
          @click="index++"
        >
          <ChevronRight :size="16" />
        </button>
      </div>
    </div>
    <RelationProof :row="selected" />
  </section>
  <div v-else-if="job.relation_check && !job.relation_check.enabled" class="audit muted-note">
    <p>变形测试 · {{ job.relation_check.message }}</p>
    <p v-if="job.relation_check.reason">Tester 的判断 · {{ job.relation_check.reason }}</p>
  </div>
  <p v-else-if="job.relation_count === 0 && job.relation_profile !== 'off'" class="muted-note">
    当前约束没有可用的变换，已跳过变形测试。
  </p>
</template>

<style scoped>
.relations {
  margin: 20px 0;
  container-type: inline-size;
}
.relations:first-child {
  margin-top: 0;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--border);
}
.rel-title,
.rounds,
.selector,
.arrows {
  display: flex;
  align-items: center;
  gap: 8px;
}
.rel-title {
  font-size: var(--text-md);
  color: var(--ink);
}
.rel-title svg {
  color: var(--brand);
}
.rel-title > span {
  margin-left: auto;
  font-size: 12px;
  color: var(--ink-3);
}
.rel-title span span {
  color: var(--success);
}
.rel-title span span.miss {
  color: var(--danger);
}
.audit {
  margin: 10px 0;
  color: var(--ink-2);
  font-size: 13px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}
.audit p {
  margin: 0;
}
.rounds {
  margin: 6px 0 14px;
  border-bottom: 1px solid var(--border);
  gap: clamp(8px, 3.5cqi, 20px);
}
.rounds button {
  padding: 9px 1px;
  margin-bottom: -1px;
  border-bottom: 2px solid transparent;
  font-size: 13px;
  font-weight: 550;
  color: var(--ink-2);
  text-align: left;
}
.rounds button span {
  color: var(--success);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.rounds button.miss span {
  color: var(--danger);
}
.rounds button.active {
  border-color: var(--brand);
  color: var(--brand);
  font-weight: 650;
}
.rounds button:hover {
  color: var(--brand);
}
.selector {
  margin-top: 12px;
}
.selector select {
  flex: 1;
  min-width: 0;
  height: 36px;
  font-size: 13px;
  text-overflow: ellipsis;
}
.arrows {
  gap: 0;
  border: 1px solid var(--border-strong);
  border-radius: 8px;
}
.arrows button {
  display: grid;
  place-items: center;
  height: 34px;
  width: 34px;
  color: var(--ink-2);
}
.arrows button + button {
  border-left: 1px solid var(--border);
}
.arrows button:not(:disabled):hover {
  color: var(--brand);
  background: var(--brand-soft);
}
.arrows button:disabled {
  opacity: 0.4;
}
@container (width < 380px) {
  .rounds button {
    flex: 1;
    text-align: center;
  }
  .rounds button span {
    display: block;
  }
}
</style>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, GitCompareArrows } from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{ row: Row }>()
const rel = computed(() => props.row.relation)
const roles = [
  ['candidate', '待检程序'],
  ['reference', '参考程序'],
]
function output(v: Row) {
  return v.status === 'ok' ? v.stdout.trim() || '空输出' : v.status
}
</script>
<template>
  <div class="proof">
    <div class="law">
      <span class="law-chip"><GitCompareArrows :size="14" /><b>{{ rel.name }}</b></span>
      <span>{{ rel.law }}</span>
    </div>
    <div class="pair">
      <div>
        <small>原始输入</small>
        <pre>{{ rel.source.trim() || '（空串）' }}</pre>
      </div>
      <span class="pair-arrow" aria-hidden="true"><ArrowRight :size="14" /></span>
      <div>
        <small>变形输入</small>
        <pre>{{ row.input.trim() || '（空串）' }}</pre>
      </div>
    </div>
    <div class="proof-lines">
      <div
        class="proof-line"
        v-for="[key, title] in roles"
        :key="key"
        :class="{ wrong: rel.violations.includes(key) }"
      >
        <span>{{ title }}</span>
        <b>{{ output(rel.before[key]) }}</b>
        <ArrowRight :size="14" class="delta-arrow" />
        <b>{{ output(row[key]) }}</b>
        <strong>{{
          rel.violations.includes(key)
            ? '违反关系'
            : row.failure_kind?.startsWith('relation_') && row.failure_kind !== 'relation_violation'
              ? '未判定'
              : '符合关系'
        }}</strong>
      </div>
    </div>
    <p v-if="row.failure_kind === 'disagreement'">同一组输入，两份代码算出了不同的答案。</p>
  </div>
</template>
<style scoped>
.proof {
  margin: 14px 0 4px;
  font-size: var(--text-sm);
  line-height: 1.65;
}

.law,
.pair,
.proof-line {
  display: flex;
  align-items: center;
  gap: 10px;
}

.law {
  flex-wrap: wrap;
  gap: 6px 10px;
}

.law-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  font-size: 12px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
}

.law b {
  font-weight: 650;
}

.law > span:last-child {
  color: var(--ink-2);
  font-size: 13px;
}

.pair {
  margin: 12px 0;
  color: var(--ink-4);
}

.pair > div {
  flex: 1;
  min-width: 0;
  padding: 11px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.pair-arrow {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 26px;
  height: 26px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: 50%;
}

.pair small {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--ink-3);
}

.pair pre {
  margin: 5px 0 0;
  font: 550 var(--text-base) / 1.5 var(--font-mono);
  color: var(--ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.proof-lines {
  display: grid;
  gap: 6px;
}

.proof-line {
  gap: 8px;
  padding: 9px 12px;
  background: var(--surface);
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
}

.proof-line.wrong {
  background: color-mix(in srgb, var(--danger-soft) 55%, var(--surface));
  border-color: var(--danger-border);
}

.proof-line span {
  min-width: 68px;
  font-size: var(--text-xs);
  font-weight: 580;
  color: var(--ink-2);
}

.delta-arrow {
  color: var(--ink-4);
}

.proof-line b {
  flex: 1;
  min-width: 0;
  font: 680 var(--text-lg) var(--font-mono);
  font-variant-numeric: tabular-nums;
  text-align: center;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.proof-line strong {
  min-width: 72px;
  padding: 2px 9px;
  font-size: 11.5px;
  font-weight: 620;
  text-align: center;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
}

.wrong strong {
  color: var(--danger);
  background: var(--danger-soft);
  border-color: var(--danger-border);
}

.wrong b:last-of-type,
.proof p {
  color: var(--danger);
}

.proof p {
  margin-top: 8px;
  font-size: var(--text-xs);
  font-weight: 540;
}

@media (max-width: 520px) {
  .proof-line {
    gap: 4px;
    padding: 8px;
    font-size: var(--text-xs);
  }

  .pair {
    gap: 5px;
  }

  .pair > div {
    padding: 8px;
  }

  .pair-arrow {
    width: 20px;
    height: 20px;
  }

  .proof-line span,
  .proof-line strong {
    min-width: 0;
  }

  .proof-line b {
    font-size: var(--text-md);
  }
}
</style>

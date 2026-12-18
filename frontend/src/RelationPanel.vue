<script setup lang="ts">
import { computed, ref } from 'vue'
import { Layers3 } from 'lucide-vue-next'
import RelationProof from './RelationProof.vue'
type Row = Record<string, any>
const props = defineProps<{ job: Row }>()
const records = computed<Row[]>(() => props.job.tests.filter((t: Row) => t.relation))
const chosen = ref(-1)
const selected = computed(
  () => records.value[chosen.value] || records.value.find((r) => !r.passed) || records.value[0],
)
const rounds = computed(() => Array.from(new Set(records.value.map((r) => r.round))))
const tests = (round: number) => records.value.filter((r) => r.round === round)
</script>
<template>
  <section class="relations" v-if="records.length">
    <div class="rel-title">
      <span class="rel-icon"><Layers3 :size="15" /></span>
      <b>变形测试</b>
      <span class="rel-count">{{ new Set(records.map((t) => t.relation.name)).size }} 条规则</span>
    </div>
    <div v-if="job.relation_check" class="audit">
      <p v-if="job.relation_check.reason">Tester 推荐理由 · {{ job.relation_check.reason }}</p>
      <p>{{ job.relation_check.message }}</p>
    </div>
    <div class="rounds">
      <button
        v-for="r in rounds"
        :key="r"
        :class="{ active: selected?.round === r, miss: tests(r).some((t) => !t.passed) }"
        @click="chosen = records.indexOf(tests(r).find((t) => !t.passed) || tests(r)[0])"
      >
        {{ r ? '回归 ' + r : '首轮' }} · {{ tests(r).filter((t) => t.passed).length }}/{{ tests(r).length }}
        通过
      </button>
    </div>
    <select
      :value="records.indexOf(selected)"
      aria-label="选择变形证据"
      @change="chosen = Number(($event.target as HTMLSelectElement).value)"
    >
      <option v-for="(r, i) in tests(selected.round)" :value="records.indexOf(r)" :key="i">
        {{ r.passed ? '✓ 通过' : '× 异常' }} · {{ r.relation.name }} · 第 {{ i + 1 }} 对
      </option>
    </select>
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
  margin-bottom: 20px;
  padding: 18px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.rel-title,
.rounds {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.rel-title {
  font-size: var(--text-md);
  color: var(--ink);
}

.rel-title b {
  font-weight: 660;
}

.audit {
  margin: 12px 0;
  color: var(--ink-2);
  font-size: var(--text-sm);
  line-height: 1.75;
  overflow-wrap: anywhere;
}

.rel-icon {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: 7px;
}

.rel-count {
  margin-left: auto;
  padding: 2px 9px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 560;
  color: var(--ink-3);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
}

.rounds {
  margin: 12px 0;
}

.rounds button {
  padding: 5px 12px;
  font-size: var(--text-xs);
  font-weight: 560;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
  transition:
    border-color var(--dur) var(--ease),
    background var(--dur) var(--ease),
    box-shadow var(--dur) var(--ease);
}

.rounds button:hover {
  border-color: var(--brand);
}

.rounds button.miss {
  color: var(--danger);
  background: var(--danger-soft);
  border-color: var(--danger-border);
}

.rounds button.miss:hover {
  border-color: var(--danger);
}

.rounds button.active {
  font-weight: 650;
  border-color: currentColor;
  box-shadow: 0 0 0 2px color-mix(in srgb, currentColor 16%, transparent);
}

@media (max-width: 540px) {
  .relations {
    padding: 13px;
  }

  .rel-count {
    margin-left: 0;
  }
}
</style>

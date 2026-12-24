<script setup lang="ts">
import { executionLabel } from './programOutput'
import { computed } from 'vue'
import { ArrowRight, CircleCheck, CircleAlert, CircleHelp } from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{ row: Row }>()
const rel = computed(() => props.row.relation)
function output(v: Row) {
  return v.status === 'ok' ? v.stdout.trim() || '空输出' : executionLabel(v.status)
}
const roles = computed(() =>
  ['candidate', 'reference'].map((key) => {
    const before = rel.value.before[key],
      after = props.row[key]
    const wrong = rel.value.violations.includes(key)
    const undecided =
      !wrong &&
      [before, after].some((run) => {
        if (run.status !== 'ok') return true
        const value = run.stdout.trim()
        const significant = value.replace(/^([+-]?)0*/, '$1').replace(/^\+/, '')
        return !/^[+-]?\d+$/.test(value) || significant.length > 256
      })
    return {
      key,
      title: key === 'candidate' ? '待检程序' : '参考程序',
      before: output(before),
      after: output(after),
      wrong,
      undecided,
    }
  }),
)
</script>

<template>
  <div class="proof">
    <p class="law">
      <b>{{ rel.name }}</b
      >{{ rel.law }}
    </p>
    <div class="pair">
      <div>
        <small>原始输入</small>
        <pre>{{ rel.source.trimEnd() || '（空串）' }}</pre>
      </div>
      <ArrowRight :size="16" aria-hidden="true" />
      <div>
        <small>变形输入</small>
        <pre>{{ row.input.trimEnd() || '（空串）' }}</pre>
      </div>
    </div>
    <div class="proof-lines">
      <div
        v-for="role in roles"
        :key="role.key"
        class="proof-line"
        :class="{ wrong: role.wrong, unknown: role.undecided }"
      >
        <span>{{ role.title }}</span>
        <div class="outputs">
          <code>{{ role.before }}</code>
          <ArrowRight class="delta" :size="15" aria-label="变为" />
          <code>{{ role.after }}</code>
        </div>
        <strong>
          <CircleAlert v-if="role.wrong" :size="15" />
          <CircleHelp v-else-if="role.undecided" :size="15" />
          <CircleCheck v-else :size="15" />
          {{ role.wrong ? '违反关系' : role.undecided ? '未判定' : '符合关系' }}
        </strong>
      </div>
    </div>
    <p v-if="row.failure_kind === 'disagreement'" class="warning">同一组输入，两份代码算出了不同的答案。</p>
  </div>
</template>
<style scoped>
.proof {
  container-type: inline-size;
  margin: 12px 0 0;
  color: var(--ink-2);
  font-size: 13px;
  line-height: 1.7;
}
.law {
  margin: 0;
  overflow-wrap: anywhere;
}
.law b {
  color: var(--ink);
  margin-right: 10px;
}
.pair,
.outputs {
  display: grid;
  align-items: center;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  gap: 10px;
}
.pair {
  margin: 12px 0 6px;
}
.pair div {
  align-self: stretch;
  padding: 10px 13px;
  background: var(--surface-2);
  border-radius: 8px;
}
.pair small {
  font-size: 12px;
  color: var(--ink-3);
}
.pair pre {
  margin: 4px 0 0;
  font: 500 14px/1.6 var(--font-mono);
  color: var(--ink);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.pair svg,
.delta {
  color: var(--ink-3);
}
.proof-lines {
  display: grid;
  gap: 4px;
}
.proof-line {
  display: grid;
  align-items: center;
  grid-template-columns: 72px minmax(0, 1fr) 72px;
  gap: 8px;
  padding: 9px 12px;
  border: 1px solid transparent;
  border-radius: 8px;
}
.proof-line.wrong {
  background: var(--danger-soft);
  border-color: var(--danger-border);
}
.proof-line span {
  font-weight: 550;
}
.outputs code {
  font: 600 15px/1.45 var(--font-mono);
  text-align: center;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.proof-line strong {
  display: inline-flex;
  align-items: center;
  justify-content: end;
  gap: 5px;
  font-size: 12px;
  font-weight: 550;
  color: var(--success);
}
.unknown strong {
  color: var(--warn);
}
.wrong strong,
.wrong code:last-child,
.warning {
  color: var(--danger);
}
.warning {
  margin: 8px 0 0;
}
@container (width < 460px) {
  .proof-line {
    grid-template-columns: 1fr 1fr;
    padding: 8px;
    gap: 3px;
    border-color: var(--border-subtle);
  }
  .pair,
  .outputs {
    gap: 6px;
  }
  .pair div {
    padding: 8px;
  }
  .outputs {
    grid-row: 2;
    grid-column: 1/-1;
    margin-inline: -8px;
  }
  .pair pre,
  .outputs code {
    font-size: 13px;
  }
}
@container (width < 250px) {
  .pair,
  .outputs {
    grid-template-columns: 1fr;
    justify-items: center;
  }
  .pair div {
    width: 100%;
  }
  .pair svg,
  .delta {
    transform: rotate(90deg);
  }
}
</style>

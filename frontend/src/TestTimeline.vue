<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight } from 'lucide-vue-next'

type Row = Record<string, any>
type Group = { label: string; cases: Row[]; passed: number }
const props = defineProps<{ rows: Row[] }>()
defineEmits<{ inspect: [row: Row] }>()
const groups = computed(() => {
  const parts = new Map<string, Group>()
  for (const row of props.rows) {
    const label =
      row.phase === '独立复检' ? '独立复检' : row.round ? '修复后 · 第 ' + row.round + ' 轮' : '首轮测试'
    if (!parts.has(label)) parts.set(label, { label, cases: [], passed: 0 })
    const part = parts.get(label)!
    part.cases.push(row)
    if (row.passed) part.passed++
  }
  return Array.from(parts.values())
})
const cursor = ref<{ group: number; index: number } | null>(null)
const indexes = ref<number[]>([])
function move(e: KeyboardEvent, group: number, index: number) {
  const target = e.currentTarget as HTMLElement
  const buttons = target.parentElement!.querySelectorAll('button')
  const next = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: buttons.length - 1 }[e.key]
  if (next == null || !buttons[next]) return
  e.preventDefault()
  indexes.value[group] = next
  buttons[next].focus()
}
function hint(row: Row, index: number) {
  return (
    '#' + (index + 1) + '  ' + (row.relation?.name || row.category) + ' · ' + (row.passed ? '通过' : '失败')
  )
}
function pct(g: Group) {
  return g.cases.length ? Math.round((g.passed / g.cases.length) * 100) : 0
}
</script>

<template>
  <div class="timeline panel" v-if="groups.length" aria-label="各轮测试结果">
    <section v-for="(g, j) in groups" :key="g.label" :class="{ clean: g.passed === g.cases.length }">
      <span v-if="j" class="step" aria-hidden="true"><ArrowRight :size="14" /></span>
      <div class="totals">
        <div class="totals-label">
          <span>{{ g.label }}</span>
          <em class="rate-pill" :class="{ ok: g.passed === g.cases.length }">{{ pct(g) }}%</em>
        </div>
        <b
          >{{ g.passed }}<small> / {{ g.cases.length }}</small></b
        >
      </div>
      <div class="track" role="group" :aria-label="g.label" @mouseleave="cursor = null">
        <button
          v-for="(row, i) in g.cases"
          :key="i"
          :tabindex="(indexes[j] || 0) === i ? 0 : -1"
          :aria-label="hint(row, i)"
          :class="{ bad: !row.passed }"
          @mouseenter="cursor = { group: j, index: i }"
          @focus="cursor = { group: j, index: i }"
          @blur="cursor = null"
          @keydown="move($event, j, i)"
          @click="$emit('inspect', row)"
        ></button>
        <span
          v-if="cursor?.group === j && g.cases[cursor.index]"
          class="tip"
          :class="{ bad: !g.cases[cursor.index].passed }"
          :style="{
            left: 'clamp(82px,' + ((cursor.index + 0.5) / g.cases.length) * 100 + '%,100% - 82px)',
          }"
        >
          <i></i>{{ hint(g.cases[cursor.index], cursor.index) }}
        </span>
      </div>
    </section>
  </div>
</template>

<style scoped>
.timeline {
  display: flex;
  gap: 34px;
  margin: 0 0 20px;
  padding: 16px 20px;
  overflow: visible;
}

.timeline section {
  flex: 1;
  min-width: 0;
  position: relative;
  padding: 12px 15px 11px;
  background: var(--surface-2);
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  transition: border-color var(--dur) var(--ease);
}

.timeline section.clean {
  border-color: color-mix(in srgb, var(--brand) 22%, var(--border-subtle));
}

.step {
  position: absolute;
  top: 50%;
  left: -27px;
  transform: translateY(-50%);
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  color: var(--ink-3);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 50%;
}

.totals {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  color: var(--ink-2);
  font-size: 13px;
}

.totals-label {
  display: flex;
  align-items: center;
  gap: 7px;
  font-weight: 580;
}

.rate-pill {
  font-style: normal;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 650;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  color: var(--danger);
  background: var(--danger-soft);
  border: 1px solid var(--danger-border);
}

.rate-pill.ok {
  color: var(--brand);
  background: var(--brand-soft);
  border-color: var(--brand-border);
}

.totals b {
  font: 700 20px/1.2 var(--font-mono);
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}

.totals small {
  font-size: 13px;
  font-weight: 450;
  color: var(--ink-3);
}

.track {
  position: relative;
  display: flex;
  margin-top: 8px;
  padding: 4px 5px;
  background: var(--surface);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
}

.track button {
  flex: 1;
  display: block;
  height: 22px;
  min-width: 0;
  padding: 3px 0;
  cursor: pointer;
  position: relative;
  color: var(--brand);
  z-index: 1;
}

.track button::after {
  content: '';
  display: block;
  inset: 3px 0;
  position: absolute;
  background: currentColor;
  border-radius: 2px;
  opacity: 0.78;
  border-right: 1px solid var(--surface);
  transition:
    transform 120ms var(--ease),
    opacity 120ms var(--ease);
}

.track button:last-of-type::after {
  border-right: 0;
}

.track button.bad {
  color: var(--danger);
}

.track button.bad::after {
  opacity: 1;
  top: 1px;
  bottom: 1px;
}

.track button:hover::after,
.track button:focus-visible::after {
  inset: -1px -1px;
  opacity: 1;
  border: none;
  box-shadow: 0 0 10px currentColor;
}

.track button:hover,
.track button:focus-visible {
  z-index: 2;
}

.tip {
  position: absolute;
  bottom: calc(100% + 8px);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  pointer-events: none;
  transform: translateX(-50%);
  z-index: 6;
  border-radius: 8px;
  padding: 6px 11px;
  background: #0a1715;
  color: #eaf7f2;
  border: 1px solid rgb(75 232 176 / 30%);
  font-family: var(--font-mono);
  font-size: 11.5px;
  white-space: nowrap;
  box-shadow: var(--shadow);
}

.tip i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--deep-accent);
}

.tip.bad {
  border-color: rgb(255 138 115 / 38%);
}

.tip.bad i {
  background: #ff8a73;
}

@media (max-width: 1160px) {
  .timeline {
    gap: 18px;
    padding: 14px;
  }

  .step {
    display: none;
  }

  .totals {
    font-size: 12px;
  }

  .totals b {
    font-size: 17px;
  }
}

@media (max-width: 860px) {
  .timeline {
    display: grid;
    gap: 8px;
  }

  .timeline section {
    display: grid;
    grid-template-columns: 180px 1fr;
    align-items: center;
    gap: 14px;
  }

  .track {
    margin-top: 0;
  }
}

@media (max-width: 500px) {
  .timeline {
    gap: 10px;
  }

  .timeline section {
    display: block;
  }

  .totals {
    margin-bottom: 6px;
  }

  .track button {
    height: 18px;
  }
}
</style>

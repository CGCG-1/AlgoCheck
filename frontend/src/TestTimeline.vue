<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { testStage } from './testStage'
import { CircleCheck, CircleAlert, ChevronRight, Clock3 } from 'lucide-vue-next'

type Row = Record<string, any>
type Group = { label: string; cases: Row[]; passed: number }
const props = defineProps<{ rows: Row[]; active?: string }>()
defineEmits<{ inspect: [row: Row]; stage: [label: string, failedOnly: boolean] }>()

// All stages share a width. Use the measured width for both the layout and arrow-key navigation.
const tracks = ref<HTMLElement[]>([])
const maxColumns = ref(56)
watch(
  () => tracks.value[0],
  (track, _, onCleanup) => {
    if (!track) return
    const minWidth = matchMedia('(pointer: coarse)').matches ? 14 : 6
    const observer = new ResizeObserver(([entry]) => {
      maxColumns.value = Math.max(1, Math.floor(entry.contentRect.width / minWidth))
    })
    observer.observe(track)
    onCleanup(() => observer.disconnect())
  },
)

const groups = computed(() => {
  const parts = new Map<string, Group>()
  for (const row of props.rows) {
    const label = testStage(row)
    if (!parts.has(label)) parts.set(label, { label, cases: [], passed: 0 })
    const part = parts.get(label)!
    part.cases.push(row)
    if (row.passed) part.passed++
  }
  return Array.from(parts.values(), (g) => ({
    ...g,
    missed: g.cases.length - g.passed,
    firstFailure: Math.max(
      0,
      g.cases.findIndex((test) => !test.passed),
    ),
    // Keep the last row balanced even when there are hundreds of test cases.
    columns: Math.ceil(g.cases.length / Math.ceil(g.cases.length / maxColumns.value)),
  }))
})

const cursor = ref<{ group: number; index: number } | null>(null)
const indexes = ref<number[]>([])
function move(event: KeyboardEvent, group: number, index: number) {
  const target = event.currentTarget as HTMLElement
  const buttons = target.parentElement!.querySelectorAll('button')
  const columns = groups.value[group].columns
  const destinations: Record<string, number> = {
    ArrowLeft: index - 1,
    ArrowRight: index + 1,
    Home: 0,
    End: buttons.length - 1,
  }
  if (buttons.length > columns) {
    destinations.ArrowUp = Math.max(0, index - columns)
    destinations.ArrowDown = Math.min(buttons.length - 1, index + columns)
  }
  const next = destinations[event.key]
  if (next == null || !buttons[next]) return
  event.preventDefault()
  buttons[next].focus()
}
function select(group: number, index: number) {
  indexes.value[group] = index
  cursor.value = { group, index }
}
function hint(row: Row, index: number) {
  return (
    '#' + (index + 1) + '  ' + (row.relation?.name || row.category) + ' · ' + (row.passed ? '通过' : '未通过')
  )
}
</script>

<template>
  <div v-if="groups.length" class="timeline panel" role="group" aria-label="各轮测试结果">
    <div class="stages" :class="{ four: groups.length === 4 }">
      <section v-for="(g, j) in groups" :key="g.label" :class="{ missed: g.missed }">
        <button
          class="totals"
          :aria-label="
            g.label +
            (g.missed ? '，查看 ' + g.missed + ' 个未通过用例' : '，查看全部 ' + g.passed + ' 个用例')
          "
          @click="$emit('stage', g.label, !!g.missed)"
        >
          <span class="stage-label">
            <CircleAlert v-if="g.missed" :size="16" aria-hidden="true" />
            <Clock3 v-else-if="g.label === active" :size="16" aria-hidden="true" class="in-flight" />
            <CircleCheck v-else :size="16" aria-hidden="true" />
            {{ g.label }}
          </span>
          <span v-if="g.missed" class="rate">{{ g.missed }} 项未通过</span>
          <b v-if="g.label === active"><small>已通过 </small>{{ g.passed }}<small> 组</small></b>
          <b v-else
            ><span class="sr-only">通过</span>{{ g.passed }}<small> / {{ g.cases.length }}</small></b
          >
          <ChevronRight class="go" :size="14" />
        </button>
        <div
          ref="tracks"
          class="track"
          role="group"
          :aria-label="
            g.label +
            '，' +
            (g.missed ? g.missed + ' 项未通过' : g.label === active ? '已通过 ' + g.passed + ' 组' : '全部通过') +
            '，方向键选择用例，回车查看详情'
          "
          :style="{ '--columns': g.columns }"
          :class="{ dense: g.columns < g.cases.length, crowded: g.cases.length > g.columns * 2 }"
          @mouseleave="cursor = null"
        >
          <button
            v-for="(row, i) in g.cases"
            :key="i"
            :tabindex="(indexes[j] ?? g.firstFailure) === i ? 0 : -1"
            :aria-label="hint(row, i)"
            aria-haspopup="dialog"
            :class="{ bad: !row.passed }"
            @mouseenter="cursor = { group: j, index: i }"
            @focus="select(j, i)"
            @blur="cursor = null"
            @keydown="move($event, j, i)"
            @keydown.esc="cursor = null"
            @click="$emit('inspect', row)"
          />
          <span v-if="cursor?.group === j && g.cases[cursor.index]" class="tip" aria-hidden="true">
            {{ hint(g.cases[cursor.index], cursor.index) }}
          </span>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.timeline {
  margin: 0 0 20px;
  padding: 18px 0;
  overflow: visible;
  container: timeline / inline-size;
  font-variant-numeric: tabular-nums;
}
.stages {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(0, 1fr);
}
section {
  padding: 0 clamp(16px, 2.2cqi, 28px);
  border-inline-start: 1px solid var(--border);
  container-type: inline-size;
}
section:first-child {
  border: 0;
}
.totals,
.stage-label {
  display: flex;
  align-items: center;
  gap: 7px;
}
.totals {
  width: 100%;
  min-height: 30px;
  margin-bottom: 5px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.45;
  color: var(--ink);
}
.go {
  color: var(--ink-3);
  transition: transform var(--dur) var(--ease);
}
.totals:hover .go {
  color: var(--brand);
  transform: translateX(2px);
}
.totals:hover .stage-label {
  color: var(--brand);
  text-decoration: underline;
  text-underline-offset: 4px;
}
.stage-label {
  white-space: nowrap;
}
.stage-label svg,
.rate {
  color: var(--success);
}
.missed .stage-label svg,
.missed .rate {
  color: var(--danger);
}
.rate {
  font-size: 12px;
  white-space: nowrap;
  font-weight: 540;
}
.totals b {
  margin-left: auto;
  font-size: 19px;
  line-height: 1.3;
  white-space: nowrap;
}
.totals small {
  font-size: 13px;
  color: var(--ink-3);
  font-weight: 500;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  overflow: hidden;
}
.track {
  position: relative;
  display: grid;
  grid-template-columns: repeat(var(--columns), minmax(0, 1fr));
  --height: 24px;
}
.track.dense {
  --height: 16px;
}
.track.crowded {
  --height: 13px;
}
.track button {
  height: var(--height);
  position: relative;
  padding: 0;
  color: var(--success);
  cursor: pointer;
  min-width: 0;
}
.track button::after {
  content: '';
  position: absolute;
  inset: 16% min(12%, 1px);
  border-radius: 2px;
  background: currentColor;
  opacity: 0.72;
  transition:
    transform 130ms,
    opacity 130ms;
}
.track button.bad {
  color: var(--danger);
}
.track button.bad::after {
  inset-block: 5%;
  opacity: 1;
}
.track button:is(:hover, :focus-visible) {
  z-index: 1;
  outline: 2px solid var(--brand);
  outline-offset: 1px;
  border-radius: 2px;
}
.track button:is(:hover, :focus-visible)::after {
  opacity: 1;
}
.tip {
  position: absolute;
  bottom: calc(100% + 34px);
  left: 50%;
  width: max-content;
  max-width: 100%;
  text-align: center;
  pointer-events: none;
  transform: translateX(-50%);
  z-index: 2;
  border-radius: 7px;
  padding: 6px 12px;
  background: var(--ink);
  color: var(--surface);
  font-size: 12px;
  overflow-wrap: anywhere;
  box-shadow: var(--shadow-sm);
}
@container (width < 295px) {
  .totals {
    font-size: 13px;
    gap: 5px;
  }
  .totals b {
    font-size: 17px;
  }
  .totals small,
  .rate {
    font-size: 12px;
  }
}
@container (width < 256px) {
  .totals {
    flex-wrap: wrap;
    row-gap: 1px;
  }
  .go {
    display: none;
  }
  .rate {
    order: 3;
    width: 100%;
    text-align: left;
    padding-left: 21px;
  }
}
@container timeline (width < 950px) {
  .stages.four {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-auto-flow: row;
    gap: 16px 0;
  }
  .stages.four section:nth-child(3) {
    border: 0;
  }
}
@container timeline (width < 690px) {
  .stages,
  .stages.four {
    grid-template-columns: 1fr;
    grid-auto-flow: row;
    gap: 14px;
  }
  section {
    display: grid;
    grid-template-columns: 260px minmax(0, 1fr);
    align-items: center;
    gap: 20px;
    border: 0;
  }
  .go {
    display: none;
  }
  .totals {
    font-size: 13px;
    margin: 0;
  }
  .totals b {
    font-size: 17px;
  }
}
@container timeline (width < 490px) {
  section {
    display: block;
  }
  .totals {
    margin-bottom: 3px;
  }
  .track {
    --height: 26px;
  }
}
@media (pointer: coarse) {
  .track.dense,
  .track.crowded {
    --height: 21px;
  }
}
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Clock3,
  FileCode2,
  FilePenLine,
  History,
  Plus,
  RefreshCw,
  Search,
  SearchX,
} from 'lucide-vue-next'

type RecordRow = Record<string, any>
const props = defineProps<{
  history: RecordRow[]
  pending: boolean
  modelLabel: (record: RecordRow) => string
  stateText: (status: string) => string
  timeText: (time: string) => string
}>()
defineEmits<{ open: [id: string]; refresh: []; create: [] }>()

const strategies: Record<string, string> = {
  shrink: '对拍并缩减反例',
  dual: '双解对拍',
  single: '单 Agent 自查',
}
const statuses = ['passed', 'needs_review', 'running', 'queued', 'error', 'interrupted']
const query = ref('')
const status = ref('all')
const provider = ref('all')
const repairsOnly = ref(false)
const sortBy = ref<'created_at' | 'seconds'>('created_at')
const descending = ref(true)
const summary = computed(() => {
  const completed = props.history.filter((r) => ['passed', 'needs_review'].includes(r.status))
  const passed = completed.filter((r) => r.status === 'passed').length
  return {
    live: props.history.filter((r) => r.provider === 'live').length,
    rate: completed.length ? Math.round((passed / completed.length) * 100) + '%' : '—',
  }
})
const rows = computed(() => {
  const term = query.value.trim().replace(/^#/, '').toLowerCase()
  const filtered = props.history.filter((r) => {
    if (status.value !== 'all' && r.status !== status.value) return false
    if (provider.value !== 'all' && r.provider !== provider.value) return false
    if (repairsOnly.value && !r.metrics?.repair_rounds) return false
    return !term || [r.title, r.id, props.modelLabel(r)].some((v) => v.toLowerCase().includes(term))
  })
  const value = (r: RecordRow) => (sortBy.value === 'seconds' ? r.metrics?.seconds : Date.parse(r.created_at))
  return filtered.sort((a, b) => {
    const left = value(a),
      right = value(b)
    if (left == null || right == null) return Number(left == null) - Number(right == null)
    return descending.value ? right - left : left - right
  })
})

function sort(field: typeof sortBy.value) {
  descending.value = sortBy.value !== field || !descending.value
  sortBy.value = field
}
function changeOrder(event: Event) {
  const order = (event.target as HTMLSelectElement).value
  sortBy.value = order.startsWith('seconds') ? 'seconds' : 'created_at'
  descending.value = order.endsWith('-desc')
}
function sortState(field: typeof sortBy.value) {
  return sortBy.value !== field ? undefined : descending.value ? 'descending' : 'ascending'
}
function reset() {
  query.value = ''
  provider.value = status.value = 'all'
  repairsOnly.value = false
}
</script>
<template>
  <div class="page-heading history-heading">
    <div>
      <h1>运行记录</h1>
      <p v-if="history.length" class="page-sub totals">
        <span
          >最近 <b>{{ history.length }}</b> 条</span
        >
        <span
          >在线模型 <b>{{ summary.live }}</b> 次</span
        >
        <span
          >已完成任务通过率 <b>{{ summary.rate }}</b></span
        >
      </p>
    </div>
    <button class="secondary-button" @click="$emit('refresh')"><RefreshCw :size="15" />刷新</button>
  </div>

  <section class="panel archive" aria-label="最近 50 条运行记录">
    <div v-if="!history.length" class="empty">
      <History :size="32" />
      <h2>还没有运行记录</h2>
      <p>开始第一次测试后，就能在这里查看代码、用例和修复过程。</p>
      <button class="primary-button" :disabled="pending" @click="$emit('create')">
        <Plus :size="16" />创建任务
      </button>
    </div>
    <template v-else>
      <div class="filters">
        <label class="query">
          <Search :size="16" />
          <input
            v-model="query"
            type="search"
            placeholder="搜索题目、任务编号或模型"
            aria-label="搜索运行记录"
          />
        </label>
        <select v-model="status" aria-label="按状态筛选">
          <option value="all">全部状态</option>
          <option v-for="s in statuses" :key="s" :value="s">{{ stateText(s) }}</option>
        </select>
        <select v-model="provider" aria-label="按来源筛选">
          <option value="all">全部来源</option>
          <option value="demo">内置演示</option>
          <option value="live">在线模型</option>
        </select>
        <select
          class="mobile-sort"
          aria-label="运行记录排序"
          :value="sortBy + (descending ? '-desc' : '-asc')"
          @change="changeOrder"
        >
          <option value="created_at-desc">最近运行</option>
          <option value="created_at-asc">最早运行</option>
          <option value="seconds-desc">耗时最长</option>
          <option value="seconds-asc">耗时最短</option>
        </select>
        <label class="repair-filter"> <input type="checkbox" v-model="repairsOnly" />只看有修复的任务 </label>
        <span class="row-count" role="status">{{ rows.length }} / {{ history.length }} 条</span>
      </div>
      <table v-if="rows.length" aria-label="验证任务">
        <thead>
          <tr>
            <th scope="col" :aria-sort="sortState('created_at')">
              <button @click="sort('created_at')">
                题目 / 时间
                <component
                  :is="sortBy !== 'created_at' ? ArrowUpDown : descending ? ArrowDown : ArrowUp"
                  :size="13"
                />
              </button>
            </th>
            <th scope="col">来源 / 策略</th>
            <th scope="col">状态</th>
            <th scope="col">正式测试</th>
            <th scope="col">独立复检</th>
            <th scope="col" :aria-sort="sortState('seconds')">
              <button @click="sort('seconds')">
                耗时
                <component
                  :is="sortBy !== 'seconds' ? ArrowUpDown : descending ? ArrowDown : ArrowUp"
                  :size="13"
                />
              </button>
            </th>
            <th scope="col" aria-label="查看详情"></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="r in rows"
            :key="r.id"
            :class="{ inactive: pending }"
            @click="!pending && $emit('open', r.id)"
          >
            <td class="task">
              <div class="task-name">
                <component
                  :is="r.mode === 'generate' ? FilePenLine : FileCode2"
                  class="mode"
                  :size="18"
                  :aria-label="r.mode === 'generate' ? '自动出题' : '检查已有题目'"
                  role="img"
                />
                <div>
                  <a
                    :href="'?job=' + encodeURIComponent(r.id)"
                    :aria-disabled="pending"
                    :title="r.title"
                    @click.exact.prevent.stop="!pending && $emit('open', r.id)"
                    @click.stop
                    @keydown.space.prevent="!pending && $emit('open', r.id)"
                  >
                    {{ r.title }}
                  </a>
                  <small
                    >{{ timeText(r.created_at) }} <code>#{{ r.id.slice(0, 8) }}</code></small
                  >
                </div>
              </div>
            </td>
            <td class="origin">
              <span :title="modelLabel(r)">{{ modelLabel(r) }}</span>
              <small>{{ strategies[r.strategy] }}</small>
            </td>
            <td class="state">
              <span :class="r.status">
                <CircleCheck v-if="r.status === 'passed'" :size="14" />
                <Clock3 v-else-if="['queued', 'running'].includes(r.status)" :size="14" />
                <CircleAlert v-else :size="14" />
                {{ stateText(r.status) }}
              </span>
              <small v-if="r.metrics?.repair_rounds">修复 {{ r.metrics.repair_rounds }} 轮</small>
            </td>
            <td class="score" data-label="正式测试">
              <template v-if="r.metrics?.final_total"
                >{{ r.metrics.final_passed }}<span> / {{ r.metrics.final_total }}</span></template
              >
              <template v-else>—</template>
            </td>
            <td class="score" data-label="独立复检">
              <template v-if="r.metrics?.holdout_total"
                >{{ r.metrics.holdout_passed }}<span> / {{ r.metrics.holdout_total }}</span></template
              >
              <template v-else>—</template>
            </td>
            <td class="score" data-label="耗时">
              {{ r.metrics?.seconds != null ? r.metrics.seconds + ' s' : '—' }}
            </td>
            <td class="open"><ChevronRight :size="16" /></td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty">
        <SearchX :size="30" />
        <h2>没有匹配的运行记录</h2>
        <button class="secondary-button" @click="reset">清除筛选条件</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.totals,
.filters,
.task-name,
.repair-filter,
.state span,
th button {
  display: flex;
  align-items: center;
}
.totals {
  flex-wrap: wrap;
  gap: 3px 12px;
  font-variant-numeric: tabular-nums;
}
.totals b {
  color: var(--ink);
  font-weight: 600;
}
.totals span + span::before {
  content: '·';
  margin-right: 12px;
  color: var(--ink-4);
}
.archive {
  container-type: inline-size;
  padding: 0;
  overflow: hidden;
  font-variant-numeric: tabular-nums;
}
.filters {
  gap: 12px;
  padding: 16px 20px;
  color: var(--ink-2);
  font-size: 13px;
}
.query {
  flex: 1 1 auto;
  max-width: 430px;
  position: relative;
}
.query svg {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--ink-3);
}
.query input {
  padding-left: 36px;
}
.filters select {
  width: 125px;
}
.mobile-sort {
  display: none;
}
.repair-filter {
  gap: 7px;
  margin-left: 4px;
  cursor: pointer;
}
.repair-filter input {
  width: 15px;
  height: 15px;
  margin: 0;
  accent-color: var(--brand);
}
.row-count {
  margin-left: auto;
  color: var(--ink-3);
  font-size: 12px;
}
table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
}
th,
td {
  padding: 14px 10px;
  text-align: left;
  font-size: 13px;
  border-bottom: 1px solid var(--border-subtle);
}
th {
  position: static;
  font: 500 12px var(--font);
  color: var(--ink-3);
  padding-block: 10px;
  background: var(--surface-2);
  border-top: 1px solid var(--border);
}
th button {
  gap: 5px;
}
th button:hover,
th[aria-sort] svg {
  color: var(--brand);
}
th:first-child,
td:first-child {
  padding-left: 22px;
}
th:nth-child(2) {
  width: 24%;
}
th:nth-child(3) {
  width: 112px;
}
th:nth-child(4),
th:nth-child(5) {
  width: 96px;
}
th:nth-child(6) {
  width: 86px;
}
th:last-child {
  width: 42px;
}
tbody tr {
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
tbody tr.inactive {
  cursor: wait;
}
tbody tr:not(.inactive):is(:hover, :focus-within) {
  background: color-mix(in srgb, var(--brand-soft) 54%, transparent);
}
tbody tr:last-child td {
  border: none;
}
tbody tr:is(:hover, :focus-within) :is(a, .open, .mode) {
  color: var(--brand);
}
.task-name {
  gap: 13px;
}
.mode,
.open {
  color: var(--ink-3);
}
.task-name div {
  min-width: 0;
}
.task a,
.origin span,
td small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.task a {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}
.task code {
  margin-left: 6px;
  font-size: 11px;
}
.origin {
  color: var(--ink-2);
}
td small {
  font-size: 12px;
  margin-top: 3px;
  color: var(--ink-3);
}
.state span {
  gap: 5px;
  white-space: nowrap;
  font-weight: 550;
  color: var(--warn);
}
.state span.passed {
  color: var(--success);
}
.state span.error,
.state span.needs_review {
  color: var(--danger);
}
.state span.running,
.state span.queued {
  color: var(--brand);
}
.score {
  white-space: nowrap;
  color: var(--ink);
}
.score span {
  color: var(--ink-3);
}
.empty {
  display: grid;
  justify-items: center;
  gap: 14px;
  padding: 72px 20px;
  text-align: center;
  color: var(--ink-3);
}
.empty h2 {
  font-size: 17px;
  color: var(--ink);
}
.empty svg {
  color: var(--brand);
}
.empty button svg {
  color: inherit;
}
@container (max-width: 960px) {
  .mode,
  .open,
  th:last-child {
    display: none;
  }
  th:nth-child(2) {
    width: 21%;
  }
  th:nth-child(3),
  th:nth-child(4),
  th:nth-child(5) {
    width: 92px;
  }
}
@container (max-width: 810px) {
  .filters {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    padding: 14px 16px;
    gap: 8px;
  }
  .query {
    grid-column: 1 / -1;
    max-width: none;
  }
  .filters select {
    display: block;
    width: 100%;
    padding-inline: 8px 19px;
    background-position:
      calc(100% - 11px) 52%,
      calc(100% - 7px) 52%;
    font-size: 13px;
  }
  .repair-filter {
    grid-column: span 2;
    margin: 0;
    min-height: 28px;
  }
  table,
  tbody {
    display: block;
  }
  thead {
    position: absolute;
    clip-path: inset(50%);
    width: 1px;
    height: 1px;
    overflow: hidden;
  }
  th button {
    visibility: hidden;
  }
  tbody tr {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    padding: 16px;
    border-top: 1px solid var(--border);
  }
  td,
  td:first-child {
    padding: 0;
    border: none;
  }
  .task {
    grid-column: 1 / 3;
  }
  .task a {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .state {
    grid-area: 1 / 3;
    justify-self: end;
    text-align: right;
  }
  .origin {
    grid-column: 1 / -1;
    font-size: 12px;
  }
  .origin span,
  .origin small {
    display: inline;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .origin small::before {
    content: ' · ';
  }
  .score {
    padding-top: 2px;
  }
  .score::before {
    content: attr(data-label);
    display: block;
    color: var(--ink-3);
    font-size: 12px;
  }
}
@container (max-width: 355px) {
  .filters,
  tbody tr {
    padding-inline: 12px;
  }
  .task code {
    display: block;
    margin-left: 0;
  }
  .repair-filter {
    font-size: 12px;
  }
  .state span {
    font-size: 12px;
  }
}
@media (max-width: 740px) {
  .history-heading.page-heading {
    flex-direction: row;
    align-items: flex-start;
    flex-wrap: nowrap;
  }
  .history-heading button {
    min-height: 35px;
    padding-inline: 10px;
  }
  .totals {
    gap: 2px 8px;
    font-size: 12px;
  }
  .totals span + span::before {
    margin-right: 8px;
  }
  .totals span:last-child {
    flex-basis: 100%;
  }
  .totals span:last-child::before {
    display: none;
  }
}
</style>

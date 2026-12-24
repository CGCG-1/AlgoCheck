<script setup lang="ts">
import BrandMark from './BrandMark.vue'
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import {
  ArrowUpRight,
  BookOpen,
  ChartNoAxesColumn,
  Check,
  ChevronRight,
  CircleCheck,
  CircleDashed,
  CircleAlert,
  History,
  LayoutDashboard,
  Monitor,
  Moon,
  PanelLeft,
  Search,
  Settings2,
  Sun,
  Container,
  Cpu,
  CornerDownLeft,
  X,
  Clock3,
} from 'lucide-vue-next'
type Row = Record<string, any>
const props = defineProps<{
  page: string
  collapsed: boolean
  checking: boolean
  history: Row[]
  health: Row
  job: Row | null
  pending: boolean
  timeText: (s: string) => string
  stateText: (s: string) => string
}>()
const emit = defineEmits<{ navigate: [section: string]; open: [id: string]; settings: []; collapse: [] }>()
const theme = defineModel<'system' | 'light' | 'dark'>('theme', { required: true })
const pages = [
  { id: 'workbench', label: '验证工作台', icon: LayoutDashboard },
  { id: 'experiments', label: '实验中心', icon: ChartNoAxesColumn },
  { id: 'history', label: '运行记录', icon: History },
  { id: 'guide', label: '项目说明', icon: BookOpen },
]
const themes = [
  { id: 'system', label: '跟随系统', icon: Monitor },
  { id: 'light', label: '浅色', icon: Sun },
  { id: 'dark', label: '深色', icon: Moon },
] as const
const activeTheme = computed(() => themes.find((t) => t.id === theme.value) || themes[0])
const readyModels = computed(
  () => props.health.profiles?.some((p: Row) => p.ready) || props.health.model_configured,
)
const waiting = computed(() => (props.checking ? '检测中' : '未连接'))
const appearance = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const query = ref('')
const cursor = ref(0)
const matches = computed(() => {
  const needle = query.value.trim().replace(/^#/, '').toLowerCase()
  return props.history.filter((item) => [item.title, item.id].some((s) => s?.toLowerCase().includes(needle)))
})
const statusIcon = (status: string) =>
  status === 'passed' ? CircleCheck : ['running', 'queued'].includes(status) ? CircleDashed : CircleAlert
function chooseTheme(id: (typeof themes)[number]['id']) {
  theme.value = id
  appearance.value?.hidePopover()
}
function showSearch() {
  if (document.querySelector('dialog[open]')) return
  appearance.value?.hidePopover()
  query.value = ''
  cursor.value = 0
  dialog.value?.showModal()
  dialog.value?.querySelector('input')?.focus()
  dialog.value?.querySelector('.options')?.scrollTo(0, 0)
}
function open(id?: string) {
  if (!id || props.pending) return
  dialog.value?.close()
  emit('open', id)
}
async function move(delta: number) {
  const n = matches.value.length
  if (!n) return
  cursor.value = (cursor.value + delta + n) % n
  await nextTick()
  document.getElementById('run-' + cursor.value)?.scrollIntoView({ block: 'nearest' })
}
function shortcuts(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (dialog.value?.open) dialog.value.close()
    else showSearch()
  }
}
onMounted(() => window.addEventListener('keydown', shortcuts))
onUnmounted(() => window.removeEventListener('keydown', shortcuts))
</script>
<template>
  <aside class="sidebar" id="workspace-nav" :class="{ collapsed }">
    <button class="brand" aria-label="AlgoCheck" @click="emit('navigate', 'workbench')">
      <BrandMark />
      <span>AlgoCheck</span>
    </button>
    <nav aria-label="主导航">
      <button
        v-for="p in pages"
        :key="p.id"
        :aria-label="p.label"
        :title="p.label"
        :aria-current="page === p.id ? 'page' : undefined"
        @click="emit('navigate', p.id)"
      >
        <component :is="p.icon" :size="18" /><span>{{ p.label }}</span>
        <small v-if="p.id === 'history' && history.length">{{ history.length }}</small>
      </button>
    </nav>
    <div v-if="history.length" class="recents">
      <button class="recent-title" @click="emit('navigate', 'history')">
        最近运行<ArrowUpRight :size="14" />
      </button>
      <button
        v-for="r in history.slice(0, 4)"
        :key="r.id"
        class="recent"
        :disabled="pending"
        :class="{ current: page === 'workbench' && job?.id === r.id }"
        :title="r.title + ' · ' + stateText(r.status)"
        @click="open(r.id)"
      >
        <component :is="statusIcon(r.status)" :class="r.status" :size="15" />
        <span>{{ r.title }}</span
        ><small>{{ timeText(r.created_at) }} <i /> {{ r.provider === 'demo' ? '演示' : '模型' }}</small>
      </button>
    </div>
    <button class="runtime" @click="emit('settings')" aria-label="查看运行环境">
      <span
        ><Cpu :size="16" />在线模型<em :class="{ ready: readyModels }">{{
          !health.ok ? waiting : readyModels ? '已配置' : '未配置'
        }}</em></span
      >
      <span
        ><Container :size="16" />Docker<em :class="{ ready: health.docker?.ready }">{{
          !health.ok ? waiting : health.docker?.ready ? '就绪' : '未就绪'
        }}</em></span
      >
    </button>
  </aside>
  <header class="topbar">
    <button
      class="icon-button collapse"
      @click="emit('collapse')"
      :title="collapsed ? '展开侧栏' : '收起侧栏'"
      aria-controls="workspace-nav"
      :aria-expanded="!collapsed"
      aria-label="切换侧栏"
    >
      <PanelLeft :size="18" />
    </button>
    <button class="mobile-brand" aria-label="返回验证工作台" @click="emit('navigate', 'workbench')">
      <BrandMark />AlgoCheck
    </button>
    <div class="crumb">
      <span>本地工作区</span><ChevronRight :size="14" /><b>{{ pages.find((p) => p.id === page)?.label }}</b>
    </div>
    <button class="finder" @click="showSearch" aria-label="快速查找任务" aria-keyshortcuts="Control+k Meta+k">
      <Search :size="16" /><span>查找任务</span><kbd>Ctrl K</kbd>
    </button>
    <button
      class="icon-button"
      popovertarget="theme-options"
      :aria-label="'外观：' + activeTheme.label"
      :title="'外观：' + activeTheme.label"
    >
      <component :is="activeTheme.icon" :size="18" />
    </button>
    <div id="theme-options" ref="appearance" popover>
      <button v-for="t in themes" :key="t.id" :aria-pressed="theme === t.id" @click="chooseTheme(t.id)">
        <component :is="t.icon" :size="16" />{{ t.label }}<Check v-if="theme === t.id" :size="15" />
      </button>
    </div>
    <button class="icon-button" aria-label="环境配置" title="环境配置" @click="emit('settings')">
      <Settings2 :size="18" />
    </button>
  </header>
  <dialog ref="dialog" aria-label="查找任务" @click.self="dialog?.close()">
    <div class="searchbar">
      <Search :size="19" />
      <input
        type="search"
        v-model="query"
        placeholder="输入题目或任务编号"
        aria-label="查找已运行的任务"
        role="combobox"
        aria-expanded="true"
        aria-controls="run-list"
        :aria-activedescendant="matches.length ? 'run-' + cursor : undefined"
        @input="cursor = 0"
        @keydown.down.prevent="move(1)"
        @keydown.up.prevent="move(-1)"
        @keydown.enter.prevent="!$event.isComposing && open(matches[cursor]?.id)"
      />
      <button class="icon-button" @click="dialog?.close()" aria-label="关闭查找"><X :size="17" /></button>
    </div>
    <div id="run-list" class="options" role="listbox" aria-label="匹配的任务">
      <button
        v-for="(r, i) in matches"
        :id="'run-' + i"
        :key="r.id"
        role="option"
        tabindex="-1"
        :aria-selected="cursor === i"
        :disabled="pending"
        @click="open(r.id)"
        @pointermove="cursor = i"
      >
        <component :is="statusIcon(r.status)" :class="r.status" :size="17" />
        <span
          >{{ r.title
          }}<small
            >{{ timeText(r.created_at) }} · #{{ r.id.slice(0, 8) }} · {{ stateText(r.status) }}</small
          ></span
        >
        <CornerDownLeft v-if="cursor === i" :size="15" />
      </button>
    </div>
    <p v-if="!matches.length">{{ history.length ? '没有找到匹配的任务' : '还没有运行记录' }}</p>
    <footer><Clock3 :size="14" />最近 {{ history.length }} 次运行<span />↑ ↓ 选择　Enter 打开</footer>
  </dialog>
</template>
<style scoped>
.mobile-brand {
  display: none;
}
.sidebar {
  position: fixed;
  left: 0;
  inset-block: 0;
  width: var(--side-width);
  background: var(--surface);
  border-right: 1px solid var(--border);
  z-index: 5;
  display: flex;
  flex-direction: column;
  padding: 0 14px 16px;
  overflow: auto;
  scrollbar-width: thin;
}
.brand,
.sidebar nav button,
.recent-title,
.runtime span,
.topbar,
.crumb,
.finder,
#theme-options button,
.options button,
.searchbar,
footer {
  display: flex;
  align-items: center;
}
.brand {
  padding-left: 11px;
  min-height: var(--topbar-height);
  gap: 9px;
  letter-spacing: -0.7px;
  font:
    750 21px 'Segoe UI',
    system-ui,
    sans-serif;
}
nav {
  display: grid;
  gap: 5px;
  margin: 26px 0;
}
nav button {
  gap: 12px;
  color: var(--ink-2);
  padding: 10px 14px;
  border-radius: 24px;
  min-height: 46px;
  font-weight: 500;
}
nav button svg {
  color: var(--ink-3);
  stroke-width: 1.8;
}
nav button:hover,
.recent:hover,
.runtime:hover,
#theme-options button:hover {
  background: var(--surface-inset);
}
.recent.current,
#theme-options button[aria-pressed='true'],
.options button[aria-selected='true'] {
  background: var(--brand-soft);
  color: var(--brand);
}
nav button[aria-current] {
  background: var(--brand-soft-2);
  color: var(--ink);
  font-weight: 650;
}
nav button[aria-current] svg {
  color: var(--brand);
}
nav button[aria-current] small {
  color: var(--ink-2);
}
nav button,
.recent,
.finder {
  transition:
    background var(--dur),
    color var(--dur);
}

nav small {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  color: var(--ink-3);
}
.recents {
  border-top: 1px solid var(--border-subtle);
  padding: 16px 0;
  margin-bottom: 16px;
}
.recent-title {
  padding: 5px 12px;
  width: 100%;
  margin-bottom: 9px;
  color: var(--ink-3);
  justify-content: space-between;
  font-size: 12px;
}
.recent-title:hover {
  color: var(--brand);
}
.recent {
  width: 100%;
  padding: 10px 12px;
  display: grid;
  grid-template-columns: 15px minmax(0, 1fr);
  text-align: left;
  align-items: center;
  gap: 2px 10px;
  border-radius: 15px;
  font-size: 14px;
  color: var(--ink-2);
}
.recent span {
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
}
.recent small,
.options small {
  color: var(--ink-3);
  grid-column: 2;
  font-size: 12px;
  display: block;
  font-variant-numeric: tabular-nums;
}
.recent small i {
  display: inline-block;
  vertical-align: middle;
  background: var(--ink-4);
  border-radius: 50%;
  width: 2px;
  height: 2px;
  margin-inline: 3px;
}
.passed {
  color: var(--success);
}
.running,
.queued {
  color: var(--brand);
}
.error,
.needs_review,
.interrupted {
  color: var(--danger);
}
.runtime {
  margin-top: auto;
  display: grid;
  gap: 12px;
  padding: 16px 12px 6px;
  border-top: 1px solid var(--border-subtle);
  font-size: 13px;
  color: var(--ink-2);
}
.runtime span {
  gap: 9px;
}
.runtime em {
  margin-left: auto;
  display: flex;
  gap: 6px;
  align-items: center;
  color: var(--ink-3);
  font-size: 12px;
  font-style: normal;
}
.runtime em::before {
  content: '';
  border-radius: 50%;
  width: 6px;
  height: 6px;
  background: var(--ink-4);
}
.runtime .ready::before {
  background: #20b58b;
}
.topbar {
  margin-inline: auto;
  max-width: var(--content-max);
  gap: 6px;
  padding: 0 var(--gutter);
  border-bottom: 1px solid var(--border);
  height: var(--topbar-height);
  color: var(--ink-3);
  background: var(--surface);
}
.crumb {
  gap: 10px;
  font-size: 13px;
}
.crumb b {
  font-weight: 550;
  color: var(--ink);
}
.collapse {
  margin-left: -8px;
  margin-right: 6px;
}
.finder {
  margin: 0 10px 0 auto;
  gap: 9px;
  padding: 10px 15px;
  border: 1px solid transparent;
  border-radius: 26px;
  min-width: 232px;
  background: var(--surface-3);
  font-size: 13px;
}
.finder:hover {
  border-color: var(--border-strong);
  color: var(--ink);
}
kbd {
  margin-left: auto;
  border-radius: 5px;
  background: var(--surface);
  font: 12px/20px var(--font);
  padding-inline: 5px;
}
#theme-options {
  inset: calc(var(--topbar-height) - 6px) var(--gutter) auto auto;
  margin: 0;
  background: var(--surface);
  color: var(--ink);
  padding: 5px;
  border-radius: 11px;
  border: 1px solid var(--border);
  box-shadow: var(--shadow);
}
#theme-options button {
  gap: 10px;
  width: 150px;
  padding: 8px 10px;
  border-radius: 6px;
  font-size: 13px;
}
#theme-options button svg:nth-child(2) {
  margin-left: auto;
}
dialog {
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-lg);
  background: var(--surface);
  color: var(--ink);
  width: min(540px, 92vw);
  margin: 14vh auto 0;
}
dialog::backdrop {
  background: #0b102c59;
  backdrop-filter: blur(3px);
}
.searchbar {
  padding: 10px 14px 10px 20px;
  border-bottom: 1px solid var(--border);
}
.searchbar input {
  background: transparent;
  box-shadow: none;
  border: 0;
  font-size: 16px;
}
.options {
  padding: 7px;
  overflow: auto;
  max-height: 54dvh;
}
.options button {
  width: 100%;
  text-align: left;
  border-radius: 9px;
  gap: 12px;
  padding: 9px 14px;
  overflow-wrap: anywhere;
}
.options span,
footer span {
  flex: 1;
}
dialog p {
  padding: 24px;
  text-align: center;
}
footer {
  border-top: 1px solid var(--border);
  padding: 11px 17px;
  font-size: 12px;
  color: var(--ink-3);
  gap: 7px;
}
@media (min-width: 761px) {
  .sidebar,
  .topbar {
    background: transparent;
    border: 0;
  }
  .topbar,
  .brand {
    padding-top: 10px;
  }
  .sidebar {
    padding-right: 0;
  }
  .recents,
  .runtime {
    border-color: var(--border);
    margin-inline: 6px;
  }
  nav button {
    padding-left: 19px;
    gap: 14px;
  }
  .sidebar.collapsed {
    padding-inline: 10px;
  }
  .collapsed .brand span,
  .collapsed nav span,
  .collapsed nav small,
  .collapsed .recents,
  .collapsed .runtime {
    display: none;
  }
  .collapsed nav button,
  .collapsed .brand {
    justify-content: center;
    padding-inline: 0;
  }
}
@media (max-width: 1150px) {
  .collapse {
    display: none;
  }
  .sidebar {
    padding-inline: 10px;
  }
  :is(.brand span, nav small, .recents, .runtime) {
    display: none;
  }
  nav button,
  .brand {
    justify-content: center;
    padding-inline: 0;
  }
}
@media (min-width: 761px) and (max-width: 1150px) {
  nav span {
    display: none;
  }
}
@media (max-width: 760px) {
  .sidebar {
    inset: auto 0 0;
    width: 100%;
    padding: 5px 6px calc(5px + env(safe-area-inset-bottom));
    border: 0;
    border-top: 1px solid var(--border);
  }
  .brand,
  .finder span,
  kbd,
  .crumb {
    display: none;
  }
  nav {
    grid-template-columns: repeat(4, 1fr);
    gap: 0;
    margin: 0;
  }
  nav button {
    position: relative;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
    padding: 7px 0;
    isolation: isolate;
  }
  nav button[aria-current] {
    background: none;
    color: var(--brand);
  }
  nav button[aria-current]::after {
    content: '';
    position: absolute;
    z-index: -1;
    inset: 3px auto auto 50%;
    transform: translateX(-50%);
    width: 52px;
    height: 26px;
    border-radius: 20px;
    background: var(--brand-soft-2);
  }
  .topbar {
    gap: 1px;
  }
  .icon-button {
    min-width: 38px;
  }
  .mobile-brand {
    display: flex;
    align-items: center;
    gap: 7px;
    font:
      700 18px 'Segoe UI',
      sans-serif;
    letter-spacing: -0.6px;
    min-height: 44px;
  }
  .mobile-brand svg {
    width: 27px;
    height: 27px;
  }
  .finder {
    min-width: 40px;
    min-height: 40px;
    justify-content: center;
    border: 0;
    margin-right: 0;
    padding: 9px;
    background: none;
  }
}
</style>

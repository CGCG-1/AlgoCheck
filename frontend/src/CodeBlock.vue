<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'
import { Check, Copy, FileCode2, FileDiff, WrapText, CircleAlert } from 'lucide-vue-next'
hljs.registerLanguage('python', python)

const props = defineProps<{ code?: string; label?: string; diff?: boolean }>()
const feedback = ref('')
const narrow = window.matchMedia('(max-width: 1220px)')
const wrapped = ref(narrow.matches)
function updateWrap() {
  wrapped.value = narrow.matches
}
narrow.addEventListener('change', updateWrap)
onUnmounted(() => narrow.removeEventListener('change', updateWrap))
const scroller = ref<HTMLElement>()
let feedbackTimer: ReturnType<typeof setTimeout>

const source = computed(() => props.code || '# 等待程序生成…')

/**
 * 整段高亮一次，再按行切开。
 * 逐行调用 highlight 会在多行字符串 / 文档字符串处断开语法高亮，
 * 而且长代码要跑上百次高亮，明显卡顿。
 * 切行时需要把跨行的标签在行尾闭合、下一行行首重新打开。
 */
function splitHighlighted(html: string): string[] {
  const out: string[] = []
  const open: { tag: string; name: string }[] = []
  let line = ''
  for (const token of html.match(/<[^>]+>|[^<]+/g) || []) {
    if (token.startsWith('<')) {
      if (token.startsWith('</')) open.pop()
      else open.push({ tag: token, name: token.match(/^<([a-zA-Z]+)/)?.[1] || 'span' })
      line += token
      continue
    }
    const parts = token.split('\n')
    parts.forEach((part, i) => {
      if (i) {
        out.push(line + open.map((o) => `</${o.name}>`).join(''))
        line = open.map((o) => o.tag).join('')
      }
      line += part
    })
  }
  out.push(line)
  return out
}

type DisplayLine = {
  text: string
  kind?: 'added' | 'removed' | 'hunk' | 'header'
  before?: number
  after?: number
}

function parseDiff(code: string): DisplayLine[] {
  let before = 0,
    after = 0
  return code.split('\n').map((text, index) => {
    if (index < 2 && /^(---|\+\+\+) /.test(text)) return { text, kind: 'header' }
    const hunk = text.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)/)
    if (hunk) {
      before = Number(hunk[1])
      after = Number(hunk[2])
      return { text, kind: 'hunk' }
    }
    if (text.startsWith('-')) return { text, kind: 'removed', before: before++ }
    if (text.startsWith('+')) return { text, kind: 'added', after: after++ }
    if (text.startsWith(' ')) return { text, before: before++, after: after++ }
    return { text }
  })
}

const lines = computed<DisplayLine[]>(() => {
  const code = source.value.replace(/\r?\n$/, '')
  if (props.diff) return parseDiff(code)
  return splitHighlighted(hljs.highlight(code, { language: 'python' }).value).map((text, index) => ({
    text,
    after: index + 1,
  }))
})
const changes = computed(() => ({
  added: lines.value.filter((line) => line.kind === 'added').length,
  removed: lines.value.filter((line) => line.kind === 'removed').length,
}))
watch(
  () => props.code,
  () => {
    scroller.value?.scrollTo(0, 0)
    feedback.value = ''
  },
)
async function copy() {
  if (!props.code) return
  try {
    await navigator.clipboard.writeText(props.code)
    feedback.value = '已复制'
  } catch {
    feedback.value = '复制失败，请手动选择代码'
  }
  clearTimeout(feedbackTimer)
  feedbackTimer = setTimeout(() => (feedback.value = ''), 2200)
}
onUnmounted(() => clearTimeout(feedbackTimer))
</script>

<template>
  <div class="code-block">
    <div class="code-toolbar">
      <span class="file">
        <FileDiff v-if="diff" :size="16" /><FileCode2 v-else :size="16" />
        <span>{{ label || 'solution.py' }}</span>
      </span>
      <div class="code-meta">
        <template v-if="diff">
          <span class="added-count" :aria-label="'新增 ' + changes.added + ' 行'">+{{ changes.added }}</span>
          <span class="removed-count" :aria-label="'删除 ' + changes.removed + ' 行'"
            >−{{ changes.removed }}</span
          >
        </template>
        <span v-else-if="code" class="count">{{ lines.length }} 行</span>
        <button
          @click="wrapped = !wrapped"
          :aria-pressed="wrapped"
          aria-label="自动换行"
          :title="wrapped ? '关闭自动换行' : '自动换行'"
        >
          <WrapText :size="16" />
        </button>
        <button @click="copy" aria-label="复制代码" title="复制代码" :disabled="!code">
          <Check v-if="feedback === '已复制'" :size="16" />
          <CircleAlert v-else-if="feedback" :size="16" />
          <Copy v-else :size="16" />
        </button>
      </div>
    </div>
    <span role="status" class="copy-message">{{ feedback }}</span>
    <div
      ref="scroller"
      class="code-scroll"
      :class="{ wrapped, diff }"
      tabindex="0"
      role="region"
      :aria-label="label || '代码'"
    >
      <div v-for="(line, i) in lines" :key="i" class="code-line" :class="line.kind">
        <span v-if="diff" class="line-number" aria-hidden="true">{{ line.before }}</span>
        <span class="line-number" aria-hidden="true">{{ line.after }}</span>
        <code v-if="diff">{{ line.text || ' ' }}</code>
        <code v-else v-html="line.text || ' '"></code>
      </div>
    </div>
  </div>
</template>

<style scoped>
.code-block {
  position: relative;
  color: var(--code-ink);
  background: var(--code-bg);
  border: 1px solid var(--code-border);
  border-radius: 10px;
  overflow: hidden;
  container-type: inline-size;
  font: 13px/1.75 var(--font-mono);
  --added: #96edc1;
  --removed: #ffb1ac;
}
.code-toolbar,
.file,
.code-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}
.code-toolbar {
  justify-content: space-between;
  padding: 6px 10px 6px 14px;
  color: var(--deep-ink-2);
  background: var(--code-bar);
  border-bottom: 1px solid var(--code-border);
}
.file {
  min-width: 0;
}
.file svg {
  flex-shrink: 0;
  color: var(--deep-accent);
}
.file span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.code-meta {
  font-size: 12px;
  white-space: nowrap;
  gap: 6px;
}
.count {
  color: var(--deep-ink-3);
}
.added-count {
  color: var(--added);
}
.removed-count {
  color: var(--removed);
}
.code-meta button {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border-radius: 6px;
  color: inherit;
}
.code-meta button:hover,
.code-meta button[aria-pressed='true'] {
  background: rgb(255 255 255 / 12%);
  color: white;
}
.code-block :focus-visible {
  outline: 2px solid var(--deep-accent);
  outline-offset: -2px;
}
.copy-message:not(:empty) {
  position: absolute;
  right: 8px;
  top: 48px;
  z-index: 1;
  padding: 6px 10px;
  font: 12px/1.5 var(--font);
  color: var(--ink);
  background: var(--surface);
  border-radius: 6px;
  box-shadow: var(--shadow-sm);
}
.code-scroll {
  max-height: min(60vh, 620px);
  overflow: auto;
  padding: 12px 0;
  scrollbar-color: #646b87 transparent;
  tab-size: 4;
}
.code-line {
  display: flex;
  min-width: max-content;
  padding-right: 16px;
  border-inline-start: 3px solid transparent;
}
.code-line:hover {
  background: rgb(255 255 255 / 4%);
}
.line-number {
  flex-shrink: 0;
  width: 5ch;
  padding-right: 1ch;
  text-align: right;
  color: var(--code-line-no);
  border-inline-end: 1px solid var(--code-border);
  user-select: none;
}
.line-number:last-of-type {
  margin-right: 1.25ch;
}
.code-line code {
  white-space: pre;
  font: inherit;
}
.wrapped .code-line {
  min-width: 0;
}
.wrapped code {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.code-line.added {
  color: var(--added);
  background: rgb(36 178 120 / 15%);
  border-inline-start-color: var(--added);
}
.code-line.removed {
  color: var(--removed);
  background: rgb(238 94 105 / 14%);
  border-inline-start-color: var(--removed);
}
.code-line.hunk {
  color: var(--deep-accent);
  background: rgb(148 145 255 / 12%);
  border-inline-start-color: var(--deep-accent);
}
.code-line.header {
  color: var(--deep-ink-3);
}
.code-scroll :deep(.hljs-keyword) {
  color: #c9b1ff;
}
.code-scroll :deep(.hljs-string) {
  color: #9de8d3;
}
.code-scroll :deep(.hljs-literal),
.code-scroll :deep(.hljs-number) {
  color: #ffca8c;
}
.code-scroll :deep(.hljs-built_in),
.code-scroll :deep(.hljs-title) {
  color: #91caff;
}
.code-scroll :deep(.hljs-comment) {
  color: #9ba6c9;
}
@container (width < 390px) {
  .code-toolbar {
    flex-wrap: wrap;
    gap: 2px;
    padding: 6px 9px;
  }
  .file {
    font-size: 12px;
  }
  .file svg {
    display: none;
  }
  .code-meta {
    margin-left: auto;
    gap: 4px;
  }
  .copy-message:not(:empty) {
    top: 68px;
  }
  .line-number {
    width: 4ch;
    padding-right: 0.5ch;
  }
  .code-line {
    padding-right: 10px;
  }
}
</style>

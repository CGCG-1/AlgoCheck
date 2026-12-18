<script setup lang="ts">
import { computed, ref } from 'vue'
import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'
import { Check, Copy } from 'lucide-vue-next'
hljs.registerLanguage('python', python)

const props = defineProps<{ code?: string; label?: string; diff?: boolean }>()
const copied = ref(false)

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

const lines = computed(() =>
  props.diff ? source.value.split('\n') : splitHighlighted(hljs.highlight(source.value, { language: 'python' }).value),
)

async function copy() {
  try {
    await navigator.clipboard.writeText(props.code || '')
    copied.value = true
    setTimeout(() => (copied.value = false), 1500)
  } catch {
    /* 剪贴板不可用时静默失败，不影响阅读代码 */
  }
}
</script>

<template>
  <div class="code-block">
    <div class="code-toolbar">
      <span>
        <span class="code-dots" aria-hidden="true"><b></b><b></b><b></b></span>
        {{ label || 'solution.py' }}
      </span>
      <div class="code-meta">
        <span class="code-lines-badge">{{ lines.length }} 行</span>
        <button class="icon-button" @click="copy" :aria-label="copied ? '已复制' : '复制代码'">
          <Check v-if="copied" :size="15" /><Copy v-else :size="15" />
        </button>
      </div>
    </div>
    <div class="code-scroll">
      <div
        v-for="(line, i) in lines"
        :key="i"
        class="code-line"
        :class="{
          added: diff && line.startsWith('+') && !line.startsWith('+++'),
          removed: diff && line.startsWith('-') && !line.startsWith('---'),
          hunk: diff && line.startsWith('@@'),
        }"
      >
        <span class="line-number">{{ i + 1 }}</span>
        <code v-if="!diff" v-html="line || ' '"></code>
        <code v-else>{{ line || ' ' }}</code>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { Expand, FileCode2, FolderOpen, Check, WrapText } from 'lucide-vue-next'
import AppDialog from './AppDialog.vue'
import StatementReference from './StatementReference.vue'

const code = defineModel<string>({ required: true })
const props = defineProps<{ standalone?: boolean; disabled?: boolean; statement?: string }>()
const expanded = ref(false)
const wrapEditor = ref(true)
const dragging = ref(false)
const fullEditor = ref<HTMLTextAreaElement>()
async function toggleEditor(open: boolean) {
  const from = open ? editor.value : fullEditor.value
  if (!from) return
  // 关闭弹窗后原编辑器已脱离文档。先记下相对位置，兼容两处不同的换行宽度。
  const progress = from.scrollTop / Math.max(1, from.scrollHeight - from.clientHeight)
  const left = from.scrollLeft
  expanded.value = open
  await nextTick()
  const to = open ? fullEditor.value : editor.value
  if (to) {
    to.focus({ preventScroll: true })
    to.setSelectionRange(from.selectionStart, from.selectionEnd, from.selectionDirection)
    to.scrollTop = progress * (to.scrollHeight - to.clientHeight)
    to.scrollLeft = left
    syncScroll()
  }
}
const input = ref<HTMLInputElement>()
const editor = ref<HTMLTextAreaElement>()
const gutter = ref<HTMLPreElement>()
const error = ref('')
const replacement = ref<{ name: string; body: string }>()
const lineCount = computed(() => code.value.split('\n').length)
const numbers = computed(() => Array.from({ length: lineCount.value }, (_, i) => i + 1).join('\n'))
function syncScroll() {
  if (gutter.value && editor.value) gutter.value.scrollTop = editor.value.scrollTop
}
async function replace(body: string) {
  code.value = body
  replacement.value = undefined
  await nextTick()
  editor.value?.setSelectionRange(0, 0)
  if (editor.value) editor.value.scrollTop = 0
}
function onDrag(event: DragEvent) {
  if (!event.dataTransfer?.types.includes('Files')) return
  event.preventDefault()
  event.dataTransfer.dropEffect = props.disabled ? 'none' : 'copy'
  dragging.value = !props.disabled
}
function drop(event: DragEvent) {
  dragging.value = false
  const files = event.dataTransfer?.files
  if (!files?.length) return
  event.preventDefault()
  if (props.disabled) return
  if (files.length !== 1) {
    error.value = '每次只能打开一个 Python 文件。'
    return
  }
  void readFile(files[0])
}
function load(event: Event) {
  const fileInput = event.target as HTMLInputElement
  const file = fileInput.files?.[0]
  if (!file) return
  fileInput.value = ''
  void readFile(file)
}
async function readFile(file: File) {
  error.value = ''
  if (!/\.py$/i.test(file.name)) {
    error.value = '请选择 Python 源文件（.py）。'
    return
  }
  if (file.size > 160000) {
    error.value = '文件过大，最多支持 40,000 个字符。'
    return
  }
  let body: string
  try {
    body = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()).replace(/\r\n?/g, '\n')
  } catch {
    error.value = '无法读取文件，请检查文件编码是否为 UTF-8。'
    return
  }
  if (!body.trim() || body.includes('\0') || body.length > 40000) {
    error.value = '请选择内容非空且不超过 40,000 个字符的 Python 源文件。'
    return
  }
  if (props.disabled) return
  if (code.value.trim() && code.value !== body) replacement.value = { name: file.name, body }
  else await replace(body)
}
onMounted(syncScroll)
</script>
<template>
  <section
    class="python"
    :class="{ panel: standalone, standalone, dragging }"
    @dragover="onDrag"
    @dragleave.self="dragging = false"
    @drop="drop"
  >
    <div v-if="dragging" class="drop-zone"><FileCode2 :size="22" />松开以打开 Python 文件</div>
    <header>
      <label for="candidate"><FileCode2 v-if="standalone" :size="16" />Python 代码<small>可选</small></label>
      <input hidden ref="input" type="file" accept=".py" @change="load" :disabled="disabled" />
      <button type="button" :disabled="disabled" @click="input?.click()">
        <FolderOpen :size="15" />打开文件
      </button>
      <button
        type="button"
        class="zoom"
        :disabled="disabled"
        aria-label="展开编辑器"
        title="展开编辑器"
        @click="toggleEditor(true)"
      >
        <Expand :size="15" />
      </button>
    </header>
    <div class="editor">
      <pre ref="gutter" aria-hidden="true">{{ numbers }}</pre>
      <textarea
        id="candidate"
        class="code-input"
        ref="editor"
        v-model="code"
        maxlength="40000"
        rows="5"
        wrap="off"
        :disabled="disabled"
        spellcheck="false"
        autocapitalize="off"
        @scroll="syncScroll"
        placeholder="# 粘贴代码或拖入 .py 文件，留空由 Solver 编写"
      ></textarea>
    </div>
    <p v-if="error" class="warning" role="alert">{{ error }}</p>
    <footer v-if="standalone">
      <span>{{
        code.trim() ? lineCount + ' 行 · ' + code.length + ' 字符' : '从标准输入读取数据，输出一个整数'
      }}</span>
      <span v-if="code.trim()" class="attached"><Check :size="14" />使用这份代码</span>
    </footer>
  </section>
  <AppDialog
    v-if="expanded"
    title="编辑 Python 代码"
    close-label="关闭编辑器"
    wide
    @close="toggleEditor(false)"
  >
    <StatementReference :statement="statement" />
    <textarea
      ref="fullEditor"
      aria-label="编辑 Python 代码"
      v-model="code"
      class="code-input expanded"
      :class="{ 'soft-wrap': wrapEditor }"
      maxlength="40000"
      spellcheck="false"
      wrap="off"
      autocapitalize="off"
      placeholder="# 粘贴代码，留空时由 Solver 编写"
    ></textarea>
    <footer>
      <span>{{ lineCount }} 行 · {{ code.length }}<span class="char-limit"> / 40,000</span> 字符</span>
      <button
        class="icon-button editor-wrap"
        type="button"
        :aria-pressed="wrapEditor"
        aria-label="自动换行"
        :title="wrapEditor ? '关闭自动换行' : '自动换行'"
        @click="wrapEditor = !wrapEditor"
      >
        <WrapText :size="17" />
      </button>
      <button type="button" class="primary-button" @click="toggleEditor(false)">完成</button>
    </footer>
  </AppDialog>
  <AppDialog v-if="replacement" title="替换代码" close-label="取消替换" @close="replacement = undefined">
    <p>用 {{ replacement.name }} 替换当前编辑器中的代码？</p>
    <footer>
      <button class="secondary-button" type="button" @click="replacement = undefined">取消</button>
      <button class="primary-button" type="button" @click="replace(replacement.body)">替换代码</button>
    </footer>
  </AppDialog>
</template>
<style scoped>
.python {
  min-width: 0;
  position: relative;
  margin: 15px 0;
}
.python.dragging > * {
  pointer-events: none;
}
.drop-zone {
  position: absolute;
  inset: 4px;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  background: color-mix(in srgb, var(--brand-soft) 95%, transparent);
  border: 2px dashed var(--brand);
  border-radius: 15px;
  color: var(--brand);
  font-weight: 580;
}
.python.standalone {
  padding: 16px 20px;
  margin: 0;
}
header,
label,
header button,
footer,
.attached {
  display: flex;
  align-items: center;
  gap: 7px;
}
header {
  font-size: 13px;
  margin-bottom: 8px;
}
label {
  margin-right: auto;
  font-weight: 550;
}
label svg {
  color: var(--brand);
}
.standalone label {
  font-size: 16px;
  font-weight: 600;
}
small,
header button {
  font-size: 12px;
  color: var(--ink-3);
  font-weight: 400;
}
header button {
  padding: 7px;
  border-radius: 8px;
}
header button:hover {
  background: var(--brand-soft);
  color: var(--brand);
}
.editor {
  display: flex;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--surface-2);
}
.editor:focus-within {
  border-color: var(--brand);
  box-shadow: var(--focus-ring);
}
.editor pre,
.editor textarea,
.expanded {
  font: 13px/1.7 var(--font-mono);
  tab-size: 4;
  padding: 12px;
  letter-spacing: 0;
  white-space: pre;
}
.editor pre {
  height: auto;
  contain: size;
  align-self: stretch;
  width: 46px;
  flex-shrink: 0;
  overflow: hidden;
  text-align: right;
  color: var(--ink-3);
  padding-inline: 10px;
  user-select: none;
}
.editor textarea {
  border: none;
  box-shadow: none;
  border-left: 1px solid var(--border);
  border-radius: 0;
  background: var(--surface);
  display: block;
  flex: 1;
  min-height: 100px;
}
.standalone textarea {
  height: clamp(164px, 21vh, 258px);
}
.expanded {
  height: 52dvh;
  font-size: 14px;
}
footer {
  justify-content: space-between;
  font-size: 12px;
  margin-top: 10px;
  color: var(--ink-3);
}
.warning {
  font-size: 12px;
  color: var(--danger);
}
.attached {
  color: var(--success);
}
@media (max-width: 420px) {
  .editor pre {
    display: none;
  }
  .editor textarea {
    border: 0;
  }
  .editor textarea::placeholder {
    font-size: 12px;
    white-space: pre-wrap;
  }
}
</style>

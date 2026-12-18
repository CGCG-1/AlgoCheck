<script setup lang="ts">
import { ref } from 'vue'
import { ArrowUpRight, Play, GitCompareArrows, CheckCircle2, AlertTriangle } from 'lucide-vue-next'
defineProps<{ busy: boolean }>()
defineEmits<{ run: []; compare: [] }>()
const fixed = ref(false)
</script>
<template>
  <section class="panel demo" :class="{ solved: fixed }">
    <div class="intro">
      <div class="intro-title">
        <span class="demo-badge"><GitCompareArrows :size="13" />变形测试示例</span>
        <h2>两份代码都忽略了负号</h2>
      </div>
      <span class="verdict-pill" :class="{ ok: fixed }">
        <CheckCircle2 v-if="fixed" :size="13" /><AlertTriangle v-else :size="13" />
        {{ fixed ? '满足不变量' : '破坏不变量' }}
      </span>
    </div>
    <p>两个数各加 2，上限也加 4，这一对应该始终符合条件。普通对拍在双解同错时会漏检，而变形测试能立刻捕捉矛盾。</p>
    <div class="example">
      <div class="math">
        <div class="math-row">
          <small>原输入</small>
          <code
            ><mark :class="{ fixed }">{{ fixed ? '−2' : '|−2|' }}</mark> + 1
            {{ fixed ? '≤' : '>' }} −1</code
          >
          <b :class="{ miss: !fixed }">{{ fixed ? '1 对' : '0 对' }}</b>
        </div>
        <div class="math-row">
          <small>变形后</small>
          <code>0 + 3 ≤ 3</code>
          <b>1 对</b>
        </div>
      </div>
      <label class="fix-toggle" :class="{ on: fixed }">
        <input v-model="fixed" type="checkbox" />
        <span>保留负号</span>
      </label>
    </div>
    <div class="actions">
      <button class="secondary-button run-demo-btn" :disabled="busy" @click="$emit('run')">
        <Play :size="14" />运行示例
      </button>
      <button class="text-link" @click="$emit('compare')">对比测试方法 <ArrowUpRight :size="14" /></button>
    </div>
  </section>
</template>
<style scoped>
.demo {
  container-type: inline-size;
  position: relative;
  padding: 20px 23px 22px;
  background:
    radial-gradient(ellipse 64% 58% at 100% 0%, color-mix(in srgb, var(--danger) 7%, transparent), transparent 72%),
    var(--surface);
  transition:
    background 0.3s var(--ease),
    border-color 0.3s var(--ease);
}

.demo.solved {
  background:
    radial-gradient(ellipse 64% 58% at 100% 0%, color-mix(in srgb, var(--brand) 9%, transparent), transparent 72%),
    var(--surface);
  border-color: var(--brand-border);
}

.intro,
.actions,
.math > div,
.example,
label {
  display: flex;
  align-items: center;
}

.intro,
.example {
  justify-content: space-between;
  gap: 12px;
}

.intro {
  align-items: flex-start;
}

.intro-title {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.demo-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  width: fit-content;
  padding: 2px 9px;
  font-size: 11px;
  font-weight: 600;
  color: var(--brand);
  background: var(--brand-soft);
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-pill);
}

.intro h2 {
  font-size: 17px;
  font-weight: 680;
  letter-spacing: -0.02em;
}

.verdict-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  font-size: 11.5px;
  font-weight: 620;
  white-space: nowrap;
  color: var(--danger);
  background: var(--danger-soft);
  border: 1px solid var(--danger-border);
  border-radius: var(--radius-pill);
  transition: all 0.25s var(--ease);
}

.verdict-pill.ok {
  color: var(--brand);
  background: var(--brand-soft);
  border-color: var(--brand-border);
}

small {
  font-size: 12px;
  font-weight: 540;
  color: var(--ink-3);
}

.demo p {
  margin: 8px 0 15px;
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.7;
}

.example {
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  margin-bottom: 16px;
}

.math {
  display: grid;
  gap: 9px;
  flex: 1;
  max-width: 340px;
}

.math-row {
  gap: 14px;
  padding: 5px 10px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--border-subtle);
}

.math b {
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 680;
  margin-left: auto;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  color: var(--brand);
  background: var(--brand-soft);
}

code {
  font: 560 14.5px var(--font-mono);
  color: var(--ink);
}

mark {
  padding: 0 4px;
  border-radius: 4px;
  background: var(--danger-soft);
  color: var(--danger);
  font-weight: 700;
}

.math .miss {
  color: var(--danger);
  background: var(--danger-soft);
}

mark.fixed {
  color: var(--brand);
  background: var(--brand-soft);
}

.fix-toggle {
  gap: 7px;
  padding: 7px 12px;
  cursor: pointer;
  color: var(--ink);
  font-size: 13px;
  font-weight: 560;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-pill);
  transition: all 0.2s var(--ease);
}

.fix-toggle:hover {
  border-color: var(--brand-border);
}

.fix-toggle.on {
  color: var(--brand);
  background: var(--brand-soft);
  border-color: var(--brand-border);
}

.actions {
  gap: 18px;
}

.actions button {
  font-size: 13px;
}

.run-demo-btn {
  padding: 8px 14px;
  color: var(--brand);
  border-color: var(--brand-border);
  background: var(--brand-soft);
}

.run-demo-btn:hover:not(:disabled) {
  background: var(--brand-soft-2);
  border-color: var(--brand);
}

@container (max-width: 445px) {
  .example {
    display: block;
  }

  .math {
    max-width: none;
  }

  .fix-toggle {
    margin-top: 12px;
    width: fit-content;
  }

  .verdict-pill {
    display: none;
  }

  .math > div {
    gap: 9px;
  }

  .actions {
    flex-wrap: wrap;
  }
}

@media (max-width: 740px) {
  .demo {
    padding: 16px;
  }
}
</style>

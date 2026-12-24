<script setup lang="ts">
import { computed } from 'vue'
import { ArrowUpRight, ArrowRight, Play, CircleCheck, FlaskConical } from 'lucide-vue-next'
import { exampleFor } from './demoExamples'
const props = defineProps<{ busy: boolean; preset: string; pairBug: string; enabled: boolean }>()
const version = defineModel<string>('version', { required: true })
defineEmits<{ run: []; compare: []; enable: [] }>()
const example = computed(() => exampleFor(props.preset, props.pairBug))
const fixed = computed({
  get: () => version.value === 'good',
  set: (on: boolean) => {
    version.value = on ? 'good' : props.preset === 'pairs' ? props.pairBug : 'bad'
  },
})
const outputs = computed(() => (fixed.value ? example.value.correct : example.value.wrong))
</script>

<template>
  <section class="panel demo" aria-label="变形测试示例">
    <div class="intro">
      <h2>
        <FlaskConical :size="17" />变形测试示例
        <small :class="{ off: !enabled }">{{ enabled ? example.name : '已关闭' }}</small>
      </h2>
      <button class="text-link" @click="$emit('compare')">对比测试方法 <ArrowUpRight :size="14" /></button>
    </div>
    <p>{{ example.rule }}</p>
    <div class="math" :key="example.name">
      <template v-for="(input, i) in example.inputs" :key="input">
        <ArrowRight v-if="i" :size="17" />
        <div>
          <small>{{ i ? '变形后' : '原输入' }}</small>
          <code :class="{ miss: !fixed && i === 0 }">{{
            !i && !fixed && example.incorrectInput ? example.incorrectInput : input
          }}</code>
          <b :key="outputs[i]" :class="{ broken: outputs[i] !== example.correct[i] }"
            >{{ outputs[i] }}{{ example.unit }}</b
          >
        </div>
      </template>
    </div>
    <div class="actions">
      <label
        ><input v-model="fixed" type="checkbox" role="switch" :disabled="busy" />{{ example.toggle }}</label
      >
      <span role="status" :class="{ ok: fixed }">
        <CircleCheck v-if="fixed" :size="14" />{{ fixed ? example.result : example.issue }}
      </span>
      <button v-if="enabled" class="text-link" :disabled="busy" @click="$emit('run')">
        <Play :size="13" />{{ fixed ? '运行正确版' : '运行示例' }}
      </button>
      <button v-else class="text-link" :disabled="busy" @click="$emit('enable')">开启变形测试</button>
    </div>
  </section>
</template>

<style scoped>
.demo {
  padding: 20px 22px 14px;
  container-type: inline-size;
}
.intro,
h2,
.math,
.math div,
.actions,
label,
.actions span {
  display: flex;
  align-items: center;
}
.intro,
h2 {
  gap: 8px;
}
.intro {
  justify-content: space-between;
  flex-wrap: wrap;
}
h2 {
  font-size: 16px;
  font-weight: 650;
}
h2 svg {
  color: var(--brand);
}
button.text-link {
  border: none;
  font-size: 13px;
  border-radius: 24px;
  margin-right: -9px;
  padding: 5px 9px;
}
button.text-link:hover {
  background: var(--brand-soft);
}
.intro button {
  color: var(--ink-3);
}
p {
  margin: 5px 0 14px;
  font-size: 14px;
  line-height: 1.65;
  color: var(--ink-2);
}
.math {
  gap: 14px;
  background: var(--surface-2);
  border-radius: 12px;
  padding: 13px 16px;
}
.math div {
  gap: 10px;
  flex: 1;
  justify-content: space-between;
  width: 100%;
}
small,
.math svg {
  color: var(--ink-3);
}
b {
  color: var(--success);
  font-size: 13px;
}
code {
  font: 550 14px var(--font-mono);
  white-space: nowrap;
}
h2 small {
  padding-left: 9px;
  border-left: 1px solid var(--border);
  line-height: 1.15;
  font-size: 13px;
  font-weight: 500;
}
.math,
.math b {
  animation: reveal 0.18s ease-out;
}
@keyframes reveal {
  from {
    opacity: 0.35;
    transform: translateY(2px);
  }
}
.math small {
  font-size: 12px;
}
.math b {
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
.miss,
.broken {
  color: var(--warn);
}
.actions {
  margin-top: 11px;
  font-size: 13px;
  gap: 12px;
  flex-wrap: wrap;
}
.actions span,
label {
  gap: 8px;
}
.actions span {
  color: var(--ink-3);
}
.actions span.ok {
  color: var(--success);
}
label {
  cursor: pointer;
  min-height: 40px;
}
.actions button {
  min-height: 40px;
  margin-left: auto;
}
@container (375px <= width < 500px) {
  .math {
    padding: 13px 11px;
    gap: 9px;
  }
  .math div {
    gap: 5px;
  }
  .math code {
    font-size: 13px;
  }
  .math b {
    font-size: 13px;
  }
  .actions {
    gap: 8px;
  }
}
@container (375px <= width < 410px) {
  .math {
    padding-inline: 9px;
    gap: 6px;
  }
  .math code {
    font-size: 12px;
  }
  .math small {
    font-size: 11px;
  }
}
@container (width < 375px) {
  .math {
    flex-direction: column;
    gap: 10px;
  }
  .math svg {
    display: none;
  }
  small {
    min-width: 40px;
  }
  .math div {
    justify-content: flex-start;
  }
  b {
    margin-left: auto;
  }
}
@container (width < 410px) {
  h2 small {
    display: none;
  }
  h2 small.off {
    display: inline;
    min-width: 0;
    font-size: 11px;
  }
  .intro button {
    font-size: 12px;
  }
  h2 {
    font-size: 15px;
  }
  .actions {
    gap: 4px;
  }
  .actions span {
    order: 3;
    width: 100%;
  }
}
</style>

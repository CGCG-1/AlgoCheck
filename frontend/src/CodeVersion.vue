<script setup lang="ts">
const variant = defineModel<string>({ required: true })
defineProps<{ preset: string; bug?: string }>()
</script>
<template>
  <label class="field-label" for="version">代码版本</label>
  <select id="version" v-model="variant">
    <option value="bad">错误版 · {{ bug }}</option>
    <option value="shared" v-if="preset === 'pairs'">两份代码都忽略负号</option>
    <option value="good">正确版</option>
  </select>
</template>

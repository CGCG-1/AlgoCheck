<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'

const props = defineProps<{ since: string | number }>()
const started = computed(() => (typeof props.since === 'number' ? props.since : Date.parse(props.since)))
const now = ref(Date.now())
let tick: number
onMounted(() => {
  tick = window.setInterval(() => (now.value = Date.now()), 1000)
})
onUnmounted(() => window.clearInterval(tick))
const elapsed = computed(() => {
  const seconds = Math.max(0, Math.floor((now.value - started.value) / 1000))
  return [Math.floor(seconds / 60), seconds % 60].map((n) => String(n).padStart(2, '0')).join(':')
})
</script>

<template>
  <span v-if="Number.isFinite(started)" class="task-time" role="timer" aria-live="off">{{ elapsed }}</span>
</template>

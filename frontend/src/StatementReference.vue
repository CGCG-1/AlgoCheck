<script setup lang="ts">
import { ChevronDown, FileText } from 'lucide-vue-next'

defineProps<{ statement?: string }>()
</script>

<template>
  <details v-if="statement?.trim()" class="statement-ref">
    <summary>
      <FileText :size="15" />对照题面
      <span aria-hidden="true">{{ statement.trim().split('\n', 1)[0] }}</span>
      <ChevronDown :size="16" />
    </summary>
    <div tabindex="0" role="region" aria-label="题面">{{ statement }}</div>
  </details>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, useId } from 'vue'
import { X } from 'lucide-vue-next'

defineProps<{ title: string; closeLabel: string; wide?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const label = useId()
const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())
onBeforeUnmount(() => dialog.value?.close())
</script>
<template>
  <dialog
    ref="dialog"
    :aria-labelledby="label"
    class="modal"
    :class="{ wide }"
    @cancel.prevent="emit('close')"
    @click.self="emit('close')"
  >
    <div class="section-title">
      <span :id="label"><slot name="icon" />{{ title }}</span>
      <button type="button" class="icon-button" autofocus @click="emit('close')" :aria-label="closeLabel">
        <X :size="19" />
      </button>
    </div>
    <div class="modal-body"><slot /></div>
  </dialog>
</template>
<style scoped>
.modal {
  color: var(--ink);
  background: var(--surface);
  padding: 0;
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  width: min(540px, calc(100% - 28px));
  max-width: 100%;
  max-height: 90dvh;
  overflow: auto;
  box-shadow: var(--shadow-lg);
  overscroll-behavior: contain;
  animation: appear 0.2s var(--ease);
}
.modal.wide {
  width: min(740px, calc(100% - 28px));
}
.section-title {
  position: sticky;
  top: 0;
  z-index: 1;
  padding-block: 10px;
  background: var(--surface);
}
.modal::backdrop {
  background: #0b102c5c;
  backdrop-filter: blur(4px);
}
@keyframes appear {
  from {
    opacity: 0;
    transform: translateY(7px);
  }
}
</style>

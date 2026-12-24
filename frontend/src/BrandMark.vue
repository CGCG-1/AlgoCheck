<script setup lang="ts">
import { useId } from 'vue'
const paint = useId()
</script>
<template>
  <svg viewBox="0 0 36 36" width="34" height="34" aria-hidden="true">
    <defs>
      <linearGradient :id="paint" x2="0.85" y2="1">
        <stop stop-color="#82acff" />
        <stop offset="1" stop-color="#2451c8" />
      </linearGradient>
    </defs>
    <path
      d="M2 27 14 5a4.6 4.6 0 0 1 8 0l12 22c1.3 2.4-.2 4.5-2.8 4.5h-6l-7.1-13.4-7.2 13.4H4.8c-2.6 0-4.1-2.1-2.8-4.5"
      :fill="'url(#' + paint + ')'"
    />
    <path d="m14 5 11.2 26.5h6c2.6 0 4.1-2.1 2.8-4.5L22 5a4.6 4.6 0 0 0-8 0" fill="#2d59d6" />
    <path
      d="m13.6 26 4.4 4.5L28.8 18"
      fill="none"
      stroke="var(--surface)"
      stroke-width="5"
      stroke-linejoin="round"
    />
    <path
      d="m14.5 27 3.5 3.5 11-12"
      fill="none"
      stroke="#819df5"
      stroke-width="3.4"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>
</template>

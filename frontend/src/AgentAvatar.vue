<script setup lang="ts">
import { computed, useId } from 'vue'
const props = defineProps<{ role: string }>()
// Unique paint servers keep the avatars usable in a repeated list or a replay.
const uid = useId()
const colors: Record<string, string[]> = {
  author: ['#cfbeff', '#9275ff', '#5941b8'],
  solver: ['#a2f1ff', '#46bcf7', '#235dca'],
  reference: ['#98ffdf', '#37d3bd', '#127c8b'],
  tester: ['#ffe4a4', '#ffb556', '#cc6231'],
  critic: ['#ffd4df', '#ff869f', '#c23f76'],
}
const tone = computed(() => colors[props.role] || colors.author)
const paint = (name: string) => 'url(#' + uid + name + ')'
</script>
<template>
  <svg viewBox="0 0 88 84" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <defs>
      <linearGradient :id="uid + 'shell'" x1=".36" y1="0" x2=".57" y2="1">
        <stop stop-color="#ffffff" />
        <stop offset=".57" stop-color="#ecedff" />
        <stop offset=".86" stop-color="#bdc5e4" />
        <stop offset="1" stop-color="#818dad" />
      </linearGradient>
      <linearGradient :id="uid + 'metal'" x1=".18" y1="0" x2=".76" y2=".95">
        <stop :stop-color="tone[0]" />
        <stop offset=".48" :stop-color="tone[1]" />
        <stop offset="1" :stop-color="tone[2]" />
      </linearGradient>
      <linearGradient :id="uid + 'glass'" x1=".28" y1="0" x2=".73" y2=".94">
        <stop stop-color="#404568" />
        <stop offset=".32" stop-color="#1a2145" />
        <stop offset=".75" stop-color="#101532" />
        <stop offset="1" stop-color="#252848" />
      </linearGradient>
      <radialGradient :id="uid + 'light'">
        <stop :stop-color="tone[1]" stop-opacity=".52" />
        <stop offset="1" :stop-color="tone[1]" stop-opacity="0" />
      </radialGradient>
    </defs>
    <g>
      <path d="M20 57Q22 49 29 51L37 59 30 71Q26 75 21 73T18 65Z" :fill="paint('shell')" />
      <path d="M61 52Q67 50 70 57L74 67Q76 75 68 74L54 63Z" :fill="paint('shell')" />
      <path d="M27 55Q44 49 61 55Q63 63 58 73Q56 79 44 79Q32 79 30 73Q26 64 27 55" :fill="paint('metal')" />
      <path d="M30 55H58L54 74Q44 79 34 74Z" :fill="paint('shell')" />
      <path d="M26 55Q44 68 62 55" stroke="#13193d" stroke-width="5" />
      <path d="M39 69H49" :stroke="tone[2]" stroke-width="4" />
      <path d="M40 68H47" :stroke="tone[0]" stroke-width="2" />
    </g>
    <g :transform="role === 'author' ? 'rotate(-6 45 45)' : role === 'critic' ? 'rotate(6 45 45)' : ''">
      <g v-if="role === 'solver' || role === 'critic'" :fill="paint('metal')">
        <path d="M20 22 22 6Q24 3 35 15L32 21ZM68 22 66 6Q64 3 53 15L56 21Z" />
      </g>
      <g v-else>
        <path d="M44 17V7" stroke="#a6b3d4" stroke-width="3" />
        <circle cx="44" cy="6" r="4.8" :fill="paint('metal')" />
        <circle cx="43" cy="5" r="1.8" :fill="tone[0]" />
      </g>
      <rect x="6" y="27" width="76" height="23" rx="9" :fill="paint('metal')" />
      <rect x="13" y="13" width="62" height="46" rx="19" :fill="paint('shell')" />
      <path d="M18 26Q21 16 32 16H56Q65 16 69 23" stroke="#fff" stroke-opacity=".94" stroke-width="2.8" />
      <path v-if="role === 'tester'" d="M37 13H51L48 20H40Z" :fill="paint('metal')" />
      <rect
        x="18"
        y="22"
        width="52"
        height="31"
        rx="14"
        :fill="paint('glass')"
        stroke="#7786ac"
        stroke-width="1.4"
      />
      <path d="M22 33Q24 25 34 25H53" stroke="white" stroke-opacity=".18" stroke-width="2.5" />
      <g :transform="role === 'critic' ? 'translate(-3 0)' : 'translate(1 0)'">
        <circle v-for="x in [34, 54]" :key="x" :cx="x" cy="38" r="13" :fill="paint('light')" />
        <g v-if="role === 'solver'" :stroke="tone[0]" stroke-width="3.6">
          <path d="m36 34-5 4 5 4m16-8 5 4-5 4" />
        </g>
        <g v-else-if="role === 'tester'" :stroke="tone[0]" stroke-width="4">
          <path d="m30 40 4-5 4 5m12 0 4-5 4 5" />
        </g>
        <g v-else :fill="tone[0]">
          <rect x="31" y="32" width="6" height="12" rx="3" />
          <rect x="51" y="32" width="6" height="12" rx="3" />
        </g>
        <path v-if="role === 'author'" d="M41 43q3 3.5 6 0" :stroke="tone[0]" stroke-width="1.8" />
        <g v-if="role === 'reference'" :stroke="tone[1]" stroke-width="1.5">
          <rect x="25" y="30" width="17" height="16" rx="6" />
          <rect x="46" y="30" width="17" height="16" rx="6" />
          <path d="M42 37H46" />
        </g>
        <g v-if="role === 'critic'">
          <path d="M64 47 76 60" :stroke="tone[2]" stroke-width="6" />
          <circle
            cx="55"
            cy="38"
            r="13"
            :stroke="tone[0]"
            stroke-width="3.6"
            fill="#ffbecd"
            fill-opacity=".12"
          />
          <path d="M48 34Q50 30 55 30" stroke="#fff" stroke-opacity=".65" stroke-width="2" />
        </g>
      </g>
    </g>
    <g v-if="role === 'author'" transform="rotate(26 70 61)">
      <rect x="67" y="40" width="7" height="31" rx="2" fill="#ffcc77" />
      <path d="M67 46H74" stroke="#fff" stroke-width="3" />
      <path d="M67 71 70.5 78 74 71Z" fill="#fff1cf" />
    </g>
  </svg>
</template>

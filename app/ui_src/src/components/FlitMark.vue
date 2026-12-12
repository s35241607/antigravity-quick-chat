<script setup lang="ts">
import { useId } from 'vue'

/**
 * Flit's mark, the small-size drawing (assets/brand/flit-mark-small.svg): a bubble whose
 * tail sweeps back like a motion trail, with the AI spark. Gradient ids are unique per
 * instance so several marks on one page never share a definition.
 */
withDefaults(defineProps<{ size?: number }>(), { size: 18 })

const uid = `flit-mark-${useId()}`
</script>

<template>
  <svg
    class="flit-mark"
    :width="size"
    :height="size"
    viewBox="0 0 32 32"
    aria-hidden="true"
    focusable="false"
  >
    <defs>
      <linearGradient :id="`${uid}-tile`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#3a4bb0" />
        <stop offset="0.6" stop-color="#2a2370" />
        <stop offset="1" stop-color="#5a1f62" />
      </linearGradient>
      <linearGradient :id="`${uid}-spark`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#3f6dff" />
        <stop offset="1" stop-color="#9b4dff" />
      </linearGradient>
    </defs>
    <rect x="1" y="1" width="30" height="30" rx="8" :fill="`url(#${uid}-tile)`" />
    <path
      fill="#ffffff"
      d="M17 6.5 H20 A6 6 0 0 1 26 12.5 V14 A6 6 0 0 1 20 20 H16.5 C13.5 20 10 22.5 6.5 26.5 C8.5 23 10.5 20.5 11 17 V12.5 A6 6 0 0 1 17 6.5 Z"
    />
    <path
      :fill="`url(#${uid}-spark)`"
      d="M18.5 9 C18.9 11.6 19.4 12.1 22 12.5 C19.4 12.9 18.9 13.4 18.5 16 C18.1 13.4 17.6 12.9 15 12.5 C17.6 12.1 18.1 11.6 18.5 9 Z"
    />
  </svg>
</template>

<style scoped>
.flit-mark {
  display: block;
  flex-shrink: 0;
}
</style>

<script setup lang="ts">
withDefaults(defineProps<{ size?: number; mood?: 'idle' | 'yes' | 'no' | 'won' | 'lost' }>(), {
  size: 96,
  mood: 'idle',
})
const gradientId = `oracle-${Math.random().toString(36).slice(2, 9)}`
</script>

<template>
  <svg class="oracle-sigil" :class="`mood-${mood}`" :width="size" :height="size" viewBox="0 0 100 100" aria-hidden="true">
    <defs>
      <radialGradient :id="gradientId" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="var(--oracle-glow, #e9c46a)" stop-opacity="0.9" />
        <stop offset="60%" stop-color="var(--oracle-glow, #e9c46a)" stop-opacity="0.15" />
        <stop offset="100%" stop-color="var(--oracle-glow, #e9c46a)" stop-opacity="0" />
      </radialGradient>
    </defs>
    <circle cx="50" cy="50" r="48" :fill="`url(#${gradientId})`" class="oracle-halo" />
    <g class="oracle-ring">
      <circle cx="50" cy="50" r="40" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 6" />
      <path d="M50 6 L53 12 L47 12 Z M50 94 L47 88 L53 88 Z M6 50 L12 47 L12 53 Z M94 50 L88 53 L88 47 Z" fill="currentColor" />
    </g>
    <polygon points="50,20 76,65 24,65" fill="none" stroke="currentColor" stroke-width="2" />
    <path d="M30 52 Q50 34 70 52 Q50 70 30 52 Z" fill="#0b0d10" stroke="currentColor" stroke-width="2" />
    <circle cx="50" cy="52" r="7" fill="var(--oracle-glow, #e9c46a)" class="oracle-eye" />
    <circle cx="50" cy="52" r="2.5" fill="#0b0d10" />
  </svg>
</template>

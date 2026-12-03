<script setup lang="ts">
import { tierFor } from '~/utils/tiers'
const props = withDefaults(defineProps<{ points: number; size?: number; showName?: boolean }>(), {
  size: 44,
  showName: false,
})
const tier = computed(() => tierFor(props.points))
</script>

<template>
  <span class="tier-badge" :title="`${tier.name} tier`" :style="{ '--tier': tier.color }">
    <svg :width="size" :height="size" viewBox="0 0 64 64" aria-hidden="true">
      <polygon points="32,3 58,17 58,47 32,61 6,47 6,17" fill="#121417" stroke="var(--tier)" stroke-width="3" />
      <polygon points="32,11 51,21 51,43 32,53 13,43 13,21" fill="none" stroke="var(--tier)" stroke-opacity="0.45" stroke-width="1.5" />
      <path d="M32 18 L40 32 L32 46 L24 32 Z" fill="var(--tier)" />
      <g fill="var(--tier)">
        <circle v-for="pip in tier.pips" :key="pip" :cx="32 + (pip - (tier.pips + 1) / 2) * 6" cy="56.5" r="1.8" />
      </g>
    </svg>
    <span v-if="showName" class="tier-name">{{ tier.name }}</span>
  </span>
</template>

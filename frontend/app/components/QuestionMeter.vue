<script setup lang="ts">
const props = defineProps<{ used: number; max: number }>()
const left = computed(() => Math.max(0, props.max - props.used))
const cells = computed(() => Array.from({ length: props.max }, (_, index) => index))
const low = computed(() => left.value <= 3)
</script>

<template>
  <div class="mana" :class="{ low }">
    <div class="mana-label">
      <span>Questions</span>
      <strong>{{ left }} / {{ max }}</strong>
    </div>
    <div class="mana-bar" role="meter" :aria-valuenow="left" :aria-valuemin="0" :aria-valuemax="max" aria-label="Questions left">
      <span v-for="index in cells" :key="index" class="mana-cell" :class="{ full: index < left }" />
    </div>
  </div>
</template>

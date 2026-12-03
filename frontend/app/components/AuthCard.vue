<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <section class="auth">
    <div class="auth-card panel">
      <div class="auth-emblem">
        <OracleSigil :size="88" />
      </div>
      <h1>{{ title }}</h1>
      <p v-if="subtitle" class="muted">{{ subtitle }}</p>
      <div class="divider" aria-hidden="true"><span /></div>
      <slot />
    </div>
  </section>
</template>

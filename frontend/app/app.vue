<script setup lang="ts">
const setup = useSetup()
onMounted(() => setup.refresh())
</script>

<template>
  <div class="shell">
    <AppHeader />
    <main class="page">
      <NuxtPage />
    </main>
    <SetupDialog />
  </div>
</template>

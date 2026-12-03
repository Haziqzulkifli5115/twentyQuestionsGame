<script setup lang="ts">
const api = useApi()
const setup = useSetup()
const resetOff = computed(() => setup.status.value !== null && !setup.status.value.email_enabled)
const email = ref('')
const error = ref('')
const message = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  busy.value = true
  try {
    const result = await api<{ message: string }>('/api/auth/forgot', 'POST', { email: email.value })
    message.value = result.message
  } catch (problem) {
    error.value = errorMessage(problem)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard title="Lost Your Key?" subtitle="Enter your email and a reset link will be sent to you.">
    <div v-if="resetOff" class="sent">
      <p class="error">Password reset is off. Add an email in Settings.</p>
      <button type="button" class="secondary" @click="setup.openWith()">Open Settings</button>
    </div>
    <div v-else-if="message" class="sent">
      <p class="notice">{{ message }}</p>
      <p class="hint-text">Check your inbox and spam folder.</p>
    </div>
    <form v-else class="form" @submit.prevent="submit">
      <label for="email">Email</label>
      <input id="email" v-model="email" type="email" autocomplete="email" maxlength="254" required>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" class="primary wide" :disabled="busy">{{ busy ? 'Sending…' : 'Send reset link' }}</button>
    </form>
    <p class="switch"><NuxtLink to="/login">Back to log in</NuxtLink></p>
  </AuthCard>
</template>

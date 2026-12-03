<script setup lang="ts">
const api = useApi()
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
    <div v-if="message" class="sent">
      <p class="notice">{{ message }}</p>
      <p class="hint-text">Running the game on your own computer without email set up? The link is printed in the terminal where <code>main.py</code> is running.</p>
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

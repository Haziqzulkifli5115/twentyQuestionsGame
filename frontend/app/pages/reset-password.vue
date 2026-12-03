<script setup lang="ts">
const api = useApi()
const { token: session, user } = useAuth()
const route = useRoute()
const token = computed(() => (typeof route.query.token === 'string' ? route.query.token : ''))
const password = ref('')
const confirm = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = passwordProblem(password.value)
  if (!error.value && password.value !== confirm.value) error.value = 'The two passwords do not match.'
  if (error.value) return
  busy.value = true
  try {
    await api('/api/auth/reset', 'POST', { token: token.value, password: password.value })
    session.value = null
    user.value = null
    await navigateTo({ path: '/login', query: { reset: '1' } })
  } catch (problem) {
    error.value = errorMessage(problem)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard title="Forge a New Key" subtitle="Reset links work once and expire after 30 minutes.">
    <div v-if="!token">
      <p class="error">This link is missing its reset code.</p>
      <p class="switch"><NuxtLink to="/forgot-password">Ask for a new link</NuxtLink></p>
    </div>
    <form v-else class="form" @submit.prevent="submit">
      <label for="password">New password</label>
      <PasswordInput id="password" v-model="password" autocomplete="new-password" />
      <p class="hint-text">At least 8 characters, with a letter and a number.</p>
      <label for="confirm">Confirm new password</label>
      <PasswordInput id="confirm" v-model="confirm" autocomplete="new-password" />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" class="primary wide" :disabled="busy">{{ busy ? 'Saving…' : 'Reset password' }}</button>
    </form>
    <p class="switch"><NuxtLink to="/login">Back to log in</NuxtLink></p>
  </AuthCard>
</template>

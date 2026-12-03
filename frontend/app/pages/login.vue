<script setup lang="ts">
const { login } = useAuth()
const setup = useSetup()
const resetOff = computed(() => setup.status.value !== null && !setup.status.value.email_enabled)
const route = useRoute()
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const notice = computed(() => (route.query.reset === '1' ? 'Your password was reset. Log in with your new password.' : ''))

async function submit() {
  error.value = ''
  busy.value = true
  try {
    await login(email.value, password.value)
    await navigateTo('/play')
  } catch (problem) {
    error.value = errorMessage(problem)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard title="Return to the Arena" subtitle="The Oracle remembers you. Log in to continue your legend.">
    <p v-if="notice" class="notice">{{ notice }}</p>
    <form class="form" @submit.prevent="submit">
      <label for="email">Email</label>
      <input id="email" v-model="email" type="email" autocomplete="email" maxlength="254" required>
      <div class="label-row">
        <label for="password">Password</label>
        <NuxtLink v-if="!resetOff" to="/forgot-password" class="small-link">Forgot password?</NuxtLink>
      </div>
      <PasswordInput id="password" v-model="password" autocomplete="current-password" />
      <p v-if="resetOff" class="hint-text">
        Password reset is off. Add an email in
        <button type="button" class="link-button" @click="setup.openWith()">Settings</button>.
      </p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" class="primary wide" :disabled="busy">{{ busy ? 'Entering…' : 'Enter the Arena' }}</button>
    </form>
    <p class="switch">New challenger? <NuxtLink to="/register">Create an account</NuxtLink></p>
  </AuthCard>
</template>

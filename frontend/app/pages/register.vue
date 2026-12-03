<script setup lang="ts">
const { register } = useAuth()
const email = ref('')
const username = ref('')
const password = ref('')
const confirm = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = usernameProblem(username.value) || passwordProblem(password.value)
  if (!error.value && password.value !== confirm.value) error.value = 'The two passwords do not match.'
  if (error.value) return
  busy.value = true
  try {
    await register(email.value, username.value.trim(), password.value)
    await navigateTo({ path: '/play', query: { welcome: '1' } })
  } catch (problem) {
    error.value = errorMessage(problem)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AuthCard title="Forge Your Legend" subtitle="Claim a unique in-game ID and a place on the leaderboard.">
    <form class="form" @submit.prevent="submit">
      <label for="email">Email</label>
      <input id="email" v-model="email" type="email" autocomplete="email" maxlength="254" required>
      <label for="username">Username</label>
      <input id="username" v-model="username" type="text" autocomplete="username" maxlength="20" required>
      <p class="hint-text">3 to 20 letters, numbers or underscores. You can change it later.</p>
      <label for="password">Password</label>
      <PasswordInput id="password" v-model="password" autocomplete="new-password" />
      <p class="hint-text">At least 8 characters, with a letter and a number.</p>
      <label for="confirm">Confirm password</label>
      <PasswordInput id="confirm" v-model="confirm" autocomplete="new-password" />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" class="primary wide" :disabled="busy">{{ busy ? 'Forging…' : 'Create account' }}</button>
    </form>
    <p class="switch">Already a challenger? <NuxtLink to="/login">Log in</NuxtLink></p>
  </AuthCard>
</template>

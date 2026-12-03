<script setup lang="ts">
import { initials, nextTier, tierFor } from '~/utils/tiers'
import { formatCost, formatTokens } from '~/utils/validation'
import type { Profile } from '~/utils/types'

const api = useApi()
const { user } = useAuth()
const profile = ref<Profile | null>(null)
const loadError = ref('')
const copied = ref(false)

const username = ref('')
const nameError = ref('')
const nameDone = ref('')
const nameBusy = ref(false)

const current = ref('')
const fresh = ref('')
const confirm = ref('')
const passError = ref('')
const passDone = ref('')
const passBusy = ref(false)

const points = computed(() => profile.value?.stats.points ?? 0)
const tier = computed(() => tierFor(points.value))
const next = computed(() => nextTier(points.value))
const tierProgress = computed(() => {
  if (!next.value) return 1
  return (points.value - tier.value.min) / (next.value.min - tier.value.min)
})

const joined = computed(() =>
  profile.value ? new Date(profile.value.created_at).toLocaleDateString(undefined, { dateStyle: 'medium' }) : '',
)

onMounted(async () => {
  try {
    profile.value = await api<Profile>('/api/me')
    username.value = profile.value.username
  } catch (problem) {
    loadError.value = errorMessage(problem)
  }
})

async function copyId() {
  if (!profile.value) return
  try {
    await navigator.clipboard.writeText(profile.value.in_game_id)
    copied.value = true
    setTimeout(() => {
      copied.value = false
    }, 1500)
  } catch {
    copied.value = false
  }
}

async function saveName() {
  nameDone.value = ''
  nameError.value = usernameProblem(username.value)
  if (nameError.value) return
  nameBusy.value = true
  try {
    profile.value = await api<Profile>('/api/me/username', 'PATCH', { username: username.value.trim() })
    user.value = profile.value
    nameDone.value = 'Username saved.'
  } catch (problem) {
    nameError.value = errorMessage(problem)
  } finally {
    nameBusy.value = false
  }
}

async function savePassword() {
  passDone.value = ''
  passError.value = passwordProblem(fresh.value)
  if (!passError.value && fresh.value !== confirm.value) passError.value = 'The two new passwords do not match.'
  if (passError.value) return
  passBusy.value = true
  try {
    await api('/api/me/password', 'POST', { current_password: current.value, new_password: fresh.value })
    current.value = ''
    fresh.value = ''
    confirm.value = ''
    passDone.value = 'Password changed. Other devices have been logged out.'
  } catch (problem) {
    passError.value = errorMessage(problem)
  } finally {
    passBusy.value = false
  }
}
</script>

<template>
  <section class="profile">
    <p v-if="loadError" class="error" role="alert">{{ loadError }}</p>
    <p v-else-if="!profile" class="muted">Loading your legend…</p>

    <template v-else>
      <div class="hero-card panel">
        <div class="portrait hero-portrait large">
          <span>{{ initials(profile.username) }}</span>
        </div>
        <div class="hero-info">
          <small class="muted">Challenger</small>
          <h1>{{ profile.username }}</h1>
          <div class="hero-id">
            <span class="tag big">{{ profile.in_game_id }}</span>
            <button type="button" class="ghost small" @click="copyId">{{ copied ? 'Copied!' : 'Copy ID' }}</button>
          </div>
          <p class="muted">{{ profile.email }} · joined {{ joined }}</p>
        </div>
        <div class="hero-tier">
          <TierBadge :points="points" :size="96" />
          <strong :style="{ color: tier.color }">{{ tier.name }}</strong>
          <div class="xp">
            <div class="xp-fill" :style="{ width: `${Math.round(tierProgress * 100)}%`, background: tier.color }" />
          </div>
          <small class="muted">{{ next ? `${next.min - points} points to ${next.name}` : 'Highest tier reached' }}</small>
        </div>
      </div>

      <div class="stats">
        <div class="panel stat"><small>Rank</small><strong>{{ profile.stats.rank ? `#${profile.stats.rank}` : '–' }}</strong></div>
        <div class="panel stat"><small>Points</small><strong>{{ profile.stats.points }}</strong></div>
        <div class="panel stat"><small>Victories</small><strong>{{ profile.stats.wins }}</strong></div>
        <div class="panel stat"><small>Battles</small><strong>{{ profile.stats.played }}</strong></div>
        <div class="panel stat"><small>Fastest win</small><strong>{{ profile.stats.best ?? '–' }}</strong></div>
      </div>

      <div class="panel usage-card">
        <div>
          <small class="muted">AI cost across all your battles</small>
          <div class="usage-cost">{{ formatCost(profile.stats.usage.cost_usd) }}</div>
        </div>
        <p class="muted">
          {{ formatTokens(profile.stats.usage.input_tokens) }} input tokens ·
          {{ formatTokens(profile.stats.usage.output_tokens) }} output tokens
        </p>
      </div>

      <div class="settings">
        <form class="panel form" @submit.prevent="saveName">
          <h2>Change username</h2>
          <p class="muted">Shown on the leaderboard. Your in-game ID never changes.</p>
          <label for="username">Username</label>
          <input id="username" v-model="username" type="text" maxlength="20" autocomplete="username" required>
          <p v-if="nameError" class="error" role="alert">{{ nameError }}</p>
          <p v-if="nameDone" class="notice">{{ nameDone }}</p>
          <button type="submit" class="primary" :disabled="nameBusy">{{ nameBusy ? 'Saving…' : 'Save username' }}</button>
        </form>

        <form class="panel form" @submit.prevent="savePassword">
          <h2>Change password</h2>
          <label for="current">Current password</label>
          <PasswordInput id="current" v-model="current" autocomplete="current-password" />
          <label for="fresh">New password</label>
          <PasswordInput id="fresh" v-model="fresh" autocomplete="new-password" />
          <label for="confirm">Confirm new password</label>
          <PasswordInput id="confirm" v-model="confirm" autocomplete="new-password" />
          <p v-if="passError" class="error" role="alert">{{ passError }}</p>
          <p v-if="passDone" class="notice">{{ passDone }}</p>
          <button type="submit" class="primary" :disabled="passBusy">{{ passBusy ? 'Saving…' : 'Change password' }}</button>
        </form>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { initials } from '~/utils/tiers'
const { user, logout } = useAuth()
const setup = useSetup()
</script>

<template>
  <header class="topbar">
    <NuxtLink to="/" class="brand">
      <OracleSigil :size="38" />
      <span class="brand-name">Twenty Questions</span>
    </NuxtLink>
    <nav class="nav">
      <template v-if="user">
      <NuxtLink to="/play">Arena</NuxtLink>
      <NuxtLink to="/leaderboard">Leaderboard</NuxtLink>
      <NuxtLink to="/profile" class="player-chip" title="Your profile">
        <span class="chip-portrait">{{ initials(user.username) }}</span>
        <span class="chip-text">
          <span>{{ user.username }}</span>
          <small>{{ user.in_game_id }}</small>
        </span>
      </NuxtLink>
        <button type="button" class="ghost small" @click="logout">Leave</button>
      </template>
      <button type="button" class="ghost small" @click="setup.openWith()">Settings</button>
    </nav>
  </header>
</template>

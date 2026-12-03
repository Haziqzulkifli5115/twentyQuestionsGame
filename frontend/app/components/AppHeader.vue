<script setup lang="ts">
import { initials } from '~/utils/tiers'
const { user, logout } = useAuth()
</script>

<template>
  <header class="topbar">
    <NuxtLink to="/" class="brand">
      <OracleSigil :size="38" />
      <span class="brand-name">Twenty Questions</span>
    </NuxtLink>
    <nav v-if="user" class="nav">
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
    </nav>
  </header>
</template>

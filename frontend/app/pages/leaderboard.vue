<script setup lang="ts">
import { TIERS } from '~/utils/tiers'
import type { Leaderboard, LeaderboardEntry } from '~/utils/types'

const api = useApi()
const board = ref<Leaderboard | null>(null)
const error = ref('')

const podium = computed(() => {
  const top = board.value?.entries.slice(0, 3) ?? []
  const order = [top[1], top[0], top[2]]
  return order.filter((entry): entry is LeaderboardEntry => Boolean(entry))
})

const meOutsideTop = computed(() => {
  const me = board.value?.me
  return me && !board.value?.entries.some((entry) => entry.is_me) ? me : null
})

onMounted(async () => {
  try {
    board.value = await api<Leaderboard>('/api/leaderboard')
  } catch (problem) {
    error.value = errorMessage(problem)
  }
})
</script>

<template>
  <section class="leaderboard">
    <div class="section-head">
      <h1>Leaderboard</h1>
      <p class="muted">A win earns 21 minus the questions used. A first-strike win earns 20. Points decide your tier.</p>
      <div class="tier-legend">
        <span v-for="tier in TIERS" :key="tier.name" class="legend-item">
          <TierBadge :points="tier.min" :size="26" />
          <span>{{ tier.name }} <small class="muted">{{ tier.min }}+</small></span>
        </span>
      </div>
    </div>

    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="!board" class="muted">Gathering the legends…</p>

    <div v-else-if="!board.entries.length" class="panel empty-board">
      <p>No battles have been won yet. Be the first legend.</p>
      <NuxtLink to="/play" class="button primary">Enter the Arena</NuxtLink>
    </div>

    <template v-else>
      <div class="podium">
        <div
          v-for="entry in podium"
          :key="entry.in_game_id"
          class="podium-spot panel"
          :class="[`place-${entry.rank}`, { me: entry.is_me }]"
        >
          <span class="podium-rank">{{ entry.rank }}</span>
          <TierBadge :points="entry.points" :size="entry.rank === 1 ? 72 : 56" />
          <strong class="podium-name">{{ entry.username }}</strong>
          <span class="tag">{{ entry.in_game_id }}</span>
          <span class="podium-points">{{ entry.points }} <small>pts</small></span>
        </div>
      </div>

      <div class="panel table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Rank</th>
              <th scope="col">Challenger</th>
              <th scope="col">Tier</th>
              <th scope="col" class="num">Points</th>
              <th scope="col" class="num">Wins</th>
              <th scope="col" class="num">Battles</th>
              <th scope="col" class="num">Best</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="entry in board.entries" :key="entry.in_game_id" :class="{ me: entry.is_me }">
              <td class="rank">#{{ entry.rank }}</td>
              <td>
                <span class="player-name">{{ entry.username }}</span>
                <span class="tag">{{ entry.in_game_id }}</span>
                <span v-if="entry.is_me" class="you">you</span>
              </td>
              <td><TierBadge :points="entry.points" :size="28" show-name /></td>
              <td class="num strong">{{ entry.points }}</td>
              <td class="num">{{ entry.wins }}</td>
              <td class="num">{{ entry.played }}</td>
              <td class="num">{{ entry.best ?? '–' }}</td>
            </tr>
            <tr v-if="meOutsideTop" class="me gap">
              <td class="rank">#{{ meOutsideTop.rank }}</td>
              <td>
                <span class="player-name">{{ meOutsideTop.username }}</span>
                <span class="tag">{{ meOutsideTop.in_game_id }}</span>
                <span class="you">you</span>
              </td>
              <td><TierBadge :points="meOutsideTop.points" :size="28" show-name /></td>
              <td class="num strong">{{ meOutsideTop.points }}</td>
              <td class="num">{{ meOutsideTop.wins }}</td>
              <td class="num">{{ meOutsideTop.played }}</td>
              <td class="num">{{ meOutsideTop.best ?? '–' }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="!board.me" class="muted foot">Finish a battle to earn your rank.</p>
      </div>
    </template>
  </section>
</template>

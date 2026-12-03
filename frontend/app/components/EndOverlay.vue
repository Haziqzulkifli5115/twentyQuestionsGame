<script setup lang="ts">
import type { GameView } from '~/utils/types'

const props = defineProps<{ view: GameView }>()
const emit = defineEmits<{ again: []; close: [] }>()
const won = computed(() => props.view.status === 'won')
const flawless = computed(() => won.value && props.view.used <= 3)
const shownPoints = ref(0)

onMounted(() => {
  if (!won.value) return
  const target = props.view.points
  const start = performance.now()
  const tick = (time: number) => {
    const progress = Math.min(1, (time - start - 600) / 1100)
    shownPoints.value = Math.max(0, Math.round(target * (1 - Math.pow(1 - Math.max(0, progress), 3))))
    if (progress < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
})
</script>

<template>
  <div class="overlay" :class="won ? 'won' : 'lost'" role="dialog" aria-modal="true" :aria-label="won ? 'Victory' : 'Defeat'">
    <div class="end-stage">
      <div class="end-banner">
        <span class="end-word">{{ won ? 'Victory' : 'Defeat' }}</span>
        <span v-if="flawless" class="flawless">Flawless</span>
      </div>

      <div class="end-card panel">
        <template v-if="won">
          <p class="end-answer">You unmasked the <strong>{{ view.answer }}</strong>.</p>
          <p class="points">+{{ shownPoints }} <span>points</span></p>
          <p class="muted">Solved with {{ view.used }} of {{ view.max }} questions.</p>
        </template>
        <template v-else>
          <div class="flip" aria-hidden="true">
            <div class="flip-inner">
              <div class="flip-face flip-front">?</div>
              <div class="flip-face flip-back">{{ view.answer }}</div>
            </div>
          </div>
          <p class="end-answer">The Oracle kept its secret: the <strong>{{ view.answer }}</strong>.</p>
          <p class="muted">Regroup. A sharper first question wins the next battle.</p>
        </template>
        <div class="end-actions">
          <button type="button" class="primary" @click="emit('again')">Fight again</button>
          <NuxtLink to="/leaderboard" class="button ghost">Leaderboard</NuxtLink>
          <button type="button" class="ghost" @click="emit('close')">Review battle</button>
        </div>
      </div>
    </div>
  </div>
</template>

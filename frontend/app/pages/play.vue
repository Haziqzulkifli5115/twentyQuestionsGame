<script setup lang="ts">
import { initials } from '~/utils/tiers'
import { formatCost, formatTokens } from '~/utils/validation'
import type { GameView, HistoryEntry } from '~/utils/types'
import { CATEGORY_ICONS } from '~/utils/types'

const api = useApi()
const route = useRoute()
const { user } = useAuth()

const view = ref<GameView | null>(null)
const text = ref('')
const busy = ref(false)
const loading = ref(true)
const error = ref('')
const shaking = ref(false)
const hurt = ref(false)
const celebrating = ref(false)
const showEnd = ref(false)
const welcome = ref(route.query.welcome === '1')
const logBox = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const floaters = ref<{ id: number; text: string; kind: string }[]>([])
let floaterId = 0

const HINT_AFTER = 10
const playing = computed(() => view.value?.status === 'playing')
const icon = computed(() => CATEGORY_ICONS[view.value?.category ?? ''] ?? '❓')
const categoryText = computed(() => {
  const name = view.value?.category ?? ''
  return /^[aeiou]/.test(name) ? `an ${name}` : `a ${name}`
})
const hintProgress = computed(() => Math.min(1, (view.value?.used ?? 0) / HINT_AFTER))
const hintState = computed(() => {
  if (!view.value) return 'locked'
  if (view.value.hint_used) return 'spent'
  if (view.value.hint_ready) return 'ready'
  return 'locked'
})
const hintTitle = computed(() => {
  if (hintState.value === 'ready') return "Use the Oracle's Eye (one hint)"
  if (hintState.value === 'spent') return 'Hint already used'
  return `Unlocks after ${HINT_AFTER} questions`
})
const oracleMood = computed(() => {
  if (!view.value) return 'idle'
  if (view.value.status === 'won') return 'lost'
  if (view.value.status === 'lost') return 'won'
  const last = view.value.history[view.value.history.length - 1]
  if (!last) return 'idle'
  if (last.reply === 'yes') return 'yes'
  if (last.reply === 'no' || last.kind === 'guess') return 'no'
  return 'idle'
})

async function scrollDown() {
  await nextTick()
  const box = logBox.value
  if (box) box.scrollTo({ top: box.scrollHeight, behavior: 'smooth' })
}

function floatText(label: string, kind: string) {
  const id = ++floaterId
  floaters.value.push({ id, text: label, kind })
  setTimeout(() => {
    floaters.value = floaters.value.filter((item) => item.id !== id)
  }, 1300)
}

function takeHit() {
  shaking.value = false
  hurt.value = false
  requestAnimationFrame(() => {
    shaking.value = true
    hurt.value = true
  })
  setTimeout(() => {
    hurt.value = false
  }, 550)
}

async function newGame() {
  error.value = ''
  celebrating.value = false
  showEnd.value = false
  try {
    view.value = await api<GameView>('/api/games', 'POST')
    await nextTick()
    input.value?.focus()
  } catch (problem) {
    error.value = errorMessage(problem)
  }
}

async function load() {
  loading.value = true
  try {
    const latest = await api<GameView | null>('/api/games/latest')
    if (latest && latest.status === 'playing') view.value = latest
    else await newGame()
  } catch (problem) {
    error.value = errorMessage(problem)
  } finally {
    loading.value = false
    scrollDown()
  }
}

async function send(action: 'ask' | 'guess' | 'hint') {
  if (!view.value || busy.value || !playing.value) return
  if (action !== 'hint' && text.value.trim().length < 2) {
    error.value = action === 'ask' ? 'Type a yes/no question first.' : 'Type your guess first.'
    takeHit()
    return
  }
  error.value = ''
  busy.value = true
  try {
    const body = action === 'hint' ? undefined : { text: text.value }
    const next = await api<GameView>(`/api/games/${view.value.id}/${action}`, 'POST', body)
    view.value = next
    if (action !== 'hint') text.value = ''
    const last = next.history.filter((entry) => entry.kind !== 'reveal').pop()
    if (next.status === 'won') {
      celebrating.value = true
      showEnd.value = true
    } else if (next.status === 'lost') {
      showEnd.value = true
    } else if (action === 'guess') {
      floatText('MISS', 'miss')
      takeHit()
    } else if (action === 'hint') {
      floatText('REVEALED', 'hint')
    } else if (last) {
      floatText(last.reply.toUpperCase(), last.reply)
    }
  } catch (problem) {
    error.value = errorMessage(problem)
    takeHit()
  } finally {
    busy.value = false
    scrollDown()
    if (playing.value) input.value?.focus()
  }
}

function onKey(event: KeyboardEvent) {
  if (event.key === 'Enter' && event.shiftKey) {
    event.preventDefault()
    send('guess')
  }
}

function logIcon(entry: HistoryEntry) {
  if (entry.kind === 'ask') return '?'
  if (entry.kind === 'guess') return '⚔'
  if (entry.kind === 'hint') return '✦'
  return '☠'
}

function replyClass(reply: string) {
  return `reply-${reply.toLowerCase().replace(/[^a-z]/g, '')}`
}

onMounted(load)
</script>

<template>
  <section class="arena" :class="{ shake: shaking }" @animationend.self="shaking = false">
    <div v-if="welcome && user" class="welcome panel">
      <div>
        <strong>Welcome to the arena, {{ user.username }}.</strong>
        Your in-game ID is <code class="tag">{{ user.in_game_id }}</code>.
      </div>
      <button type="button" class="ghost small" @click="welcome = false">Understood</button>
    </div>

    <p v-if="loading" class="muted center loading-text">Summoning the Oracle…</p>

    <template v-else-if="view">
      <header class="match-bar panel">
        <div class="combatant challenger">
          <div class="portrait hero-portrait">
            <span>{{ initials(user?.username ?? '') }}</span>
          </div>
          <div class="combatant-text">
            <small>Challenger</small>
            <strong>{{ user?.username }}</strong>
            <span class="tag">{{ user?.in_game_id }}</span>
          </div>
        </div>

        <div class="riddle">
          <small>The Oracle hides</small>
          <div class="riddle-category">
            <span class="riddle-icon" aria-hidden="true">{{ icon }}</span>
            <strong>{{ categoryText }}</strong>
          </div>
          <QuestionMeter :used="view.used" :max="view.max" />
        </div>

        <div class="combatant oracle">
          <div class="combatant-text right">
            <small>Opponent</small>
            <strong>The Oracle</strong>
            <span class="muted">answers yes or no</span>
          </div>
          <div class="portrait oracle-portrait">
            <OracleSigil :size="76" :mood="oracleMood" />
            <TransitionGroup name="float" tag="div" class="floaters">
              <span v-for="item in floaters" :key="item.id" class="floater" :class="`float-${item.kind}`">
                {{ item.text }}
              </span>
            </TransitionGroup>
          </div>
        </div>
      </header>

      <div class="battle panel">
        <div class="battle-title">
          <span>Battle log</span>
          <span class="muted">{{ view.history.length }} moves</span>
        </div>
        <ol ref="logBox" class="battle-log" aria-live="polite">
          <li v-if="!view.history.length" class="log-empty">
            The Oracle waits. Ask your first yes/no question, like <em>“Does it have legs?”</em>
          </li>
          <li v-for="(entry, index) in view.history" :key="index" class="log-row" :class="[entry.kind, replyClass(entry.reply)]">
            <span class="log-icon" aria-hidden="true">{{ logIcon(entry) }}</span>
            <span class="log-turn">{{ entry.kind === 'reveal' ? '—' : index + 1 }}</span>
            <span class="log-body">
              <template v-if="entry.kind === 'ask'">
                <span class="log-you">You ask:</span> {{ entry.text }}
              </template>
              <template v-else-if="entry.kind === 'guess'">
                <span class="log-you">You strike:</span> {{ entry.text }}
              </template>
              <template v-else-if="entry.kind === 'hint'">
                <span class="log-you">Oracle's Eye:</span> {{ entry.reply }}
              </template>
              <template v-else>{{ entry.reply }}</template>
            </span>
            <span v-if="entry.kind === 'ask' || entry.kind === 'guess'" class="log-reply">{{ entry.reply }}</span>
          </li>
        </ol>
      </div>

      <div v-if="playing" class="ability-bar panel">
        <form class="command" @submit.prevent="send('ask')">
          <input
            ref="input"
            v-model="text"
            type="text"
            maxlength="200"
            autocomplete="off"
            placeholder="Speak your question or name your guess…"
            aria-label="Your question or guess"
            :disabled="busy"
            @keydown="onKey"
          >
          <div class="abilities">
            <button type="submit" class="ability ask" :disabled="busy" title="Ask a yes/no question (Enter)">
              <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M11 11a5 5 0 1 1 7 4.6c-1.3.6-2 1.6-2 3V20" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" /><circle cx="16" cy="25.5" r="2" fill="currentColor" /></svg>
              <span class="ability-name">Ask</span>
              <kbd>Enter</kbd>
            </button>
            <button type="button" class="ability guess" :disabled="busy" title="Guess the secret (Shift+Enter)" @click="send('guess')">
              <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6 26 L20 12 M20 12 L24 6 L26 8 L20 12 M9 19 L13 23 M5 27 L7 25" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" /></svg>
              <span class="ability-name">Guess</span>
              <kbd>Shift+Enter</kbd>
            </button>
            <button
              type="button"
              class="ability ultimate"
              :class="hintState"
              :style="{ '--progress': hintProgress }"
              :disabled="busy || hintState !== 'ready'"
              :title="hintTitle"
              @click="send('hint')"
            >
              <span class="cooldown" aria-hidden="true" />
              <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3 16 Q16 4 29 16 Q16 28 3 16 Z" fill="none" stroke="currentColor" stroke-width="2.5" /><circle cx="16" cy="16" r="4.5" fill="currentColor" /></svg>
              <span class="ability-name">Hint</span>
              <kbd>{{ hintState === 'locked' ? `${Math.max(0, HINT_AFTER - view.used)} left` : hintState === 'spent' ? 'Used' : 'Ready' }}</kbd>
            </button>
          </div>
        </form>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
      </div>

      <div v-else class="ability-bar panel aftermath">
        <p :class="view.status">
          {{ view.status === 'won' ? `Victory. +${view.points} points.` : `Defeat. The secret was the ${view.answer}.` }}
        </p>
        <button type="button" class="primary" @click="newGame">Fight again</button>
      </div>

      <p class="usage-line">
        AI cost this match: <strong>{{ formatCost(view.usage.cost_usd) }}</strong>
        · {{ formatTokens(view.usage.input_tokens) }} in / {{ formatTokens(view.usage.output_tokens) }} out tokens
      </p>
    </template>

    <p v-else-if="error" class="error center" role="alert">{{ error }}</p>

    <div class="vignette" :class="{ active: hurt }" aria-hidden="true" />
    <ConfettiBurst v-if="celebrating" />
    <EndOverlay v-if="showEnd && view" :view="view" @again="newGame" @close="showEnd = false" />
  </section>
</template>

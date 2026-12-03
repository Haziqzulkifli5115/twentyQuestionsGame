<script setup lang="ts">
import type { SetupStatus } from '~/utils/types'
import { errorMessage } from '~/utils/validation'

const setup = useSetup()
const apiKey = ref('')
const model = ref('')
const email = ref('')
const appPassword = ref('')
const smtpHost = ref('')
const smtpPort = ref('')
const otherProvider = ref(false)
const keyTested = ref(false)
const keyMessage = ref('')
const keyError = ref('')
const mailMessage = ref('')
const mailError = ref('')
const saveError = ref('')
const busy = ref('')

const status = computed(() => setup.status.value)
const fromEnvironment = computed(() => status.value?.key_source === 'environment')
const keyReady = computed(() => {
  if (keyTested.value || fromEnvironment.value) return true
  return !apiKey.value.trim() && Boolean(status.value?.configured) && model.value.trim() === status.value?.model
})

function fill(current: SetupStatus | null) {
  apiKey.value = ''
  appPassword.value = ''
  model.value = current?.model ?? ''
  email.value = current?.email ?? ''
  smtpHost.value = current?.smtp_host ?? ''
  smtpPort.value = current?.smtp_port ?? ''
  otherProvider.value = Boolean(current?.smtp_host)
  keyTested.value = false
  keyMessage.value = ''
  keyError.value = ''
  mailMessage.value = ''
  mailError.value = ''
  saveError.value = ''
}

watch(() => setup.open.value, (isOpen) => {
  if (isOpen) fill(status.value)
}, { immediate: true })

watch([apiKey, model], () => {
  keyTested.value = false
  keyMessage.value = ''
})

async function testKey() {
  keyError.value = ''
  keyMessage.value = ''
  busy.value = 'key'
  try {
    const result = await $fetch<{ message: string }>('/api/setup/test-key', {
      method: 'POST',
      body: { api_key: apiKey.value, model: model.value },
    })
    keyTested.value = true
    keyMessage.value = result.message
  } catch (problem) {
    keyError.value = errorMessage(problem)
  } finally {
    busy.value = ''
  }
}

async function testEmail() {
  mailError.value = ''
  mailMessage.value = ''
  busy.value = 'mail'
  try {
    const result = await $fetch<{ message: string }>('/api/setup/test-email', {
      method: 'POST',
      body: { email: email.value, app_password: appPassword.value, smtp_host: smtpHost.value, smtp_port: smtpPort.value },
    })
    mailMessage.value = result.message
  } catch (problem) {
    mailError.value = errorMessage(problem)
  } finally {
    busy.value = ''
  }
}

async function save(skipEmail: boolean) {
  saveError.value = ''
  busy.value = 'save'
  try {
    setup.status.value = await $fetch<SetupStatus>('/api/setup/save', {
      method: 'POST',
      body: {
        api_key: apiKey.value,
        model: model.value,
        email: skipEmail ? '' : email.value,
        app_password: skipEmail ? '' : appPassword.value,
        smtp_host: skipEmail ? '' : smtpHost.value,
        smtp_port: skipEmail ? '' : smtpPort.value,
        skip_email: skipEmail,
      },
    })
    setup.close()
  } catch (problem) {
    saveError.value = errorMessage(problem)
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <div v-if="setup.open.value" class="overlay setup-overlay" role="dialog" aria-modal="true" aria-labelledby="setup-title">
    <div class="setup-card panel">
      <button v-if="status?.configured" type="button" class="ghost small setup-close" aria-label="Close settings" @click="setup.close()">✕</button>
      <h2 id="setup-title">{{ status?.configured ? 'Settings' : 'Before you play' }}</h2>
      <p v-if="setup.reason.value" class="error" role="alert">{{ setup.reason.value }}</p>
      <p v-else-if="!status?.configured" class="muted">The Oracle is powered by OpenAI. Paste your own API key once and the game remembers it.</p>

      <section class="setup-section">
        <div class="label-row">
          <label for="setup-key">OpenAI API key <span class="required">required</span></label>
          <a href="https://platform.openai.com/api-keys" target="_blank" rel="noopener noreferrer" class="small-link">Where do I get a key?</a>
        </div>
        <p v-if="fromEnvironment" class="hint-text">The key comes from your developer <code>.env</code> file ({{ status?.key_hint }}).</p>
        <template v-else>
          <PasswordInput id="setup-key" v-model="apiKey" autocomplete="off" :required="false" />
          <p v-if="status?.key_hint" class="hint-text">Saved key: {{ status.key_hint }}. Leave the box empty to keep it.</p>
          <p class="hint-text">OpenAI charges your own account for each question.</p>
        </template>
        <details class="advanced">
          <summary>Advanced</summary>
          <label for="setup-model">Model</label>
          <input id="setup-model" v-model="model" type="text" maxlength="100" autocomplete="off">
        </details>
        <div class="setup-actions">
          <button type="button" class="secondary small" :disabled="busy !== '' || fromEnvironment" @click="testKey">
            {{ busy === 'key' ? 'Testing…' : 'Test key' }}
          </button>
          <span v-if="keyMessage" class="notice">{{ keyMessage }}</span>
          <span v-if="keyError" class="error">{{ keyError }}</span>
        </div>
      </section>

      <section class="setup-section">
        <label for="setup-email">Email address <span class="optional">optional</span></label>
        <input id="setup-email" v-model="email" type="email" maxlength="254" autocomplete="email" placeholder="you@gmail.com">
        <label for="setup-app-password">Email app password <span class="optional">optional</span></label>
        <PasswordInput id="setup-app-password" v-model="appPassword" autocomplete="off" :required="false" />
        <p class="hint-text">
          Only needed if you want <strong>Forgot password</strong> to work: the game sends reset emails from this address.
          Use an <strong>app password</strong>, not your normal email password. Gmail: Google Account → Security →
          2-Step Verification → App passwords. Gmail, Outlook and Yahoo are set up automatically.
        </p>
        <button type="button" class="link-button" @click="otherProvider = !otherProvider">
          {{ otherProvider ? 'Hide server settings' : 'Other provider' }}
        </button>
        <div v-if="otherProvider" class="server-row">
          <div>
            <label for="setup-host">Mail server</label>
            <input id="setup-host" v-model="smtpHost" type="text" maxlength="200" placeholder="smtp.example.com">
          </div>
          <div>
            <label for="setup-port">Port</label>
            <input id="setup-port" v-model="smtpPort" type="text" maxlength="6" placeholder="587">
          </div>
        </div>
        <div class="setup-actions">
          <button type="button" class="ghost small" :disabled="busy !== '' || !email" @click="testEmail">
            {{ busy === 'mail' ? 'Sending…' : 'Test email' }}
          </button>
          <span v-if="mailMessage" class="notice">{{ mailMessage }}</span>
          <span v-if="mailError" class="error">{{ mailError }}</span>
        </div>
        <p class="hint-text">Without an email, a forgotten password cannot be recovered.</p>
      </section>

      <p v-if="saveError" class="error" role="alert">{{ saveError }}</p>
      <div class="setup-buttons">
        <button type="button" class="ghost" :disabled="busy !== '' || !keyReady" @click="save(true)">Skip email</button>
        <button type="button" class="primary" :disabled="busy !== '' || !keyReady" @click="save(false)">
          {{ busy === 'save' ? 'Saving…' : 'Save and play' }}
        </button>
      </div>
      <p v-if="!keyReady" class="hint-text center">Test your key to continue.</p>
      <p v-if="status" class="hint-text center">Saved privately in {{ status.settings_file }}</p>
    </div>
  </div>
</template>

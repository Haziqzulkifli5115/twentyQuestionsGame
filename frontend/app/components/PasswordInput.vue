<script setup lang="ts">
const model = defineModel<string>({ default: '' })
withDefaults(defineProps<{ id: string; autocomplete?: string; required?: boolean }>(), { required: true })
const shown = ref(false)
</script>

<template>
  <div class="password">
    <input
      :id="id"
      v-model="model"
      :type="shown ? 'text' : 'password'"
      :autocomplete="autocomplete || 'current-password'"
      maxlength="200"
      :required="required"
    >
    <button
      type="button"
      class="ghost small"
      :aria-label="shown ? 'Hide password' : 'Show password'"
      @click="shown = !shown"
    >
      {{ shown ? 'Hide' : 'Show' }}
    </button>
  </div>
</template>

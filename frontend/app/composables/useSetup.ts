import type { SetupStatus } from '~/utils/types'

export function useSetup() {
  const status = useState<SetupStatus | null>('setupStatus', () => null)
  const open = useState<boolean>('setupOpen', () => false)
  const reason = useState<string>('setupReason', () => '')

  async function refresh(): Promise<SetupStatus | null> {
    try {
      status.value = await $fetch<SetupStatus>('/api/setup/status')
    } catch {
      status.value = null
    }
    if (status.value && !status.value.configured) {
      reason.value = ''
      open.value = true
    }
    return status.value
  }

  function openWith(message = '') {
    reason.value = message
    open.value = true
  }

  function close() {
    if (status.value?.configured) {
      open.value = false
      reason.value = ''
    }
  }

  return { status, open, reason, refresh, openWith, close }
}

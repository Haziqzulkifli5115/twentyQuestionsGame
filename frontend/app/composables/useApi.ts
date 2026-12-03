import type { User } from '~/utils/types'

type Method = 'GET' | 'POST'

const PUBLIC_PAGES = ['/login', '/register', '/forgot-password', '/reset-password']

export function useApi() {
  const user = useState<User | null>('user', () => null)
  const setup = useSetup()
  const nuxtApp = useNuxtApp()

  return function api<T>(path: string, method: Method = 'GET', body?: Record<string, unknown>): Promise<T> {
    return $fetch<T>(path, {
      method,
      body,
      credentials: 'same-origin',
      async onResponseError({ response }) {
        const data = response._data as { code?: string; detail?: string } | undefined
        if (data?.code === 'openai_key') {
          setup.openWith(data.detail || 'Your OpenAI key needs attention.')
          return
        }
        if (response.status === 401 && !path.startsWith('/api/auth/') && user.value) {
          user.value = null
          if (!PUBLIC_PAGES.includes(nuxtApp.$router.currentRoute.value.path)) {
            await nuxtApp.runWithContext(() => navigateTo('/login'))
          }
        }
      },
    })
  }
}

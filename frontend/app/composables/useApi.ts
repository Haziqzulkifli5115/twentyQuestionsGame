import type { User } from '~/utils/types'

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE'

export const useToken = () =>
  useCookie<string | null>('tq_token', {
    sameSite: 'strict',
    maxAge: 60 * 60 * 24 * 7,
    default: () => null,
  })

export function useApi() {
  const token = useToken()
  const user = useState<User | null>('user', () => null)
  const nuxtApp = useNuxtApp()

  return function api<T>(path: string, method: Method = 'GET', body?: Record<string, unknown>): Promise<T> {
    return $fetch<T>(path, {
      method,
      body,
      headers: token.value ? { Authorization: `Bearer ${token.value}` } : undefined,
      async onResponseError({ response }) {
        if (response.status === 401 && token.value) {
          token.value = null
          user.value = null
          await nuxtApp.runWithContext(() => navigateTo('/login'))
        }
      },
    })
  }
}

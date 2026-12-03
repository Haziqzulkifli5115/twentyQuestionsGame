import type { AuthResult, Profile, User } from '~/utils/types'

export function useAuth() {
  const token = useToken()
  const user = useState<User | null>('user', () => null)
  const api = useApi()

  async function fetchMe(): Promise<User | null> {
    if (!token.value) {
      user.value = null
      return null
    }
    try {
      user.value = await api<Profile>('/api/me')
    } catch {
      token.value = null
      user.value = null
    }
    return user.value
  }

  function remember(result: AuthResult) {
    token.value = result.token
    user.value = result.user
  }

  async function login(email: string, password: string) {
    remember(await api<AuthResult>('/api/auth/login', 'POST', { email, password }))
  }

  async function register(email: string, username: string, password: string) {
    remember(await api<AuthResult>('/api/auth/register', 'POST', { email, username, password }))
  }

  async function logout() {
    try {
      await api('/api/auth/logout', 'POST')
    } catch {
    }
    token.value = null
    user.value = null
    await navigateTo('/login')
  }

  return { token, user, fetchMe, login, register, logout }
}

import type { AuthResult, Profile, User } from '~/utils/types'

export function useAuth() {
  const user = useState<User | null>('user', () => null)
  const checked = useState<boolean>('authChecked', () => false)
  const api = useApi()

  async function fetchMe(): Promise<User | null> {
    try {
      user.value = await api<Profile>('/api/me')
    } catch {
      user.value = null
    }
    checked.value = true
    return user.value
  }

  async function login(email: string, password: string) {
    const result = await api<AuthResult>('/api/auth/login', 'POST', { email, password })
    user.value = result.user
    checked.value = true
  }

  async function register(email: string, username: string, password: string) {
    const result = await api<AuthResult>('/api/auth/register', 'POST', { email, username, password })
    user.value = result.user
    checked.value = true
  }

  async function logout() {
    try {
      await api('/api/auth/logout', 'POST')
    } catch {
    }
    user.value = null
    await navigateTo('/login')
  }

  return { user, checked, fetchMe, login, register, logout }
}

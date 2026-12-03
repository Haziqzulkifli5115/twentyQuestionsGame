export function passwordProblem(password: string): string {
  if (password.length < 8) return 'Passwords need at least 8 characters.'
  if (password.length > 128) return 'Passwords can be at most 128 characters.'
  if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) return 'Passwords need at least one letter and one number.'
  return ''
}

export function usernameProblem(name: string): string {
  if (!/^[A-Za-z0-9_]{3,20}$/.test(name.trim())) return 'Usernames are 3 to 20 letters, numbers or underscores.'
  return ''
}

export function formatCost(usd: number): string {
  return `$${usd.toFixed(6)}`
}

export function formatTokens(count: number): string {
  return count.toLocaleString()
}

export function errorMessage(error: unknown, fallback = 'Something went wrong. Please try again.'): string {
  const failure = error as { data?: { detail?: unknown }; statusCode?: number; response?: { status?: number } }
  const detail = failure?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Please check the form and try again.'
  const status = failure?.statusCode ?? failure?.response?.status
  if (status === undefined || status >= 500) return 'Cannot reach the game server. Is main.py running on port 8401?'
  return fallback
}

const GAME_ID = '[a-f0-9]{32}'

const ALLOWED: Array<[string, RegExp]> = [
  ['POST', /^auth\/(register|login|logout|forgot|reset)$/],
  ['GET', /^me$/],
  ['POST', /^me\/(username|password)$/],
  ['POST', /^games$/],
  ['GET', /^games\/latest$/],
  ['GET', new RegExp(`^games/${GAME_ID}$`)],
  ['POST', new RegExp(`^games/${GAME_ID}/(ask|guess|hint)$`)],
  ['GET', /^leaderboard$/],
  ['GET', /^setup\/status$/],
  ['POST', /^setup\/(test-key|test-email|save)$/],
]

export default defineEventHandler(async (event) => {
  const path = (getRouterParam(event, 'path') || '').replace(/^\/+/, '')
  const allowed = ALLOWED.some(([method, pattern]) => method === event.method && pattern.test(path))
  if (!allowed) {
    throw createError({ statusCode: 404, statusMessage: 'Not found' })
  }
  const { backendUrl } = useRuntimeConfig(event)
  return proxyRequest(event, `${backendUrl}/api/${path}`)
})

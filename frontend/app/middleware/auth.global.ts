const PUBLIC_PAGES = ['/login', '/register', '/forgot-password', '/reset-password']

export default defineNuxtRouteMiddleware(async (to) => {
  const { user, token, fetchMe } = useAuth()
  if (!user.value && token.value) {
    await fetchMe()
  }
  const isPublic = PUBLIC_PAGES.includes(to.path)
  if (!user.value && !isPublic) {
    return navigateTo('/login')
  }
  if (user.value && isPublic && to.path !== '/reset-password') {
    return navigateTo('/play')
  }
})

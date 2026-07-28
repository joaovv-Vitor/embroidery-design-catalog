import type { Router } from 'vue-router'

import type { AuthStore } from './authStore'

export function safeAuthRedirect(value: unknown): string {
  if (
    typeof value !== 'string'
    || !value.startsWith('/')
    || value.startsWith('//')
    || value === '/login'
  ) {
    return '/'
  }
  return value
}

export function installAuthNavigationGuard(
  router: Router,
  store: AuthStore,
): void {
  router.beforeEach(async (to) => {
    const isPublicPage = to.meta.public === true
    const isGuestOnly = to.meta.guestOnly === true

    if (isPublicPage && !isGuestOnly) return true

    const authenticated = await store.initialize()
    if (isGuestOnly) {
      return authenticated
        ? safeAuthRedirect(to.query.redirect)
        : true
    }
    if (authenticated) return true

    return {
      path: '/login',
      query: { redirect: to.fullPath },
    }
  })
}

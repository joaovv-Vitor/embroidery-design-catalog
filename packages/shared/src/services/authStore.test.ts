import { describe, expect, it, vi } from 'vitest'

import type { AuthService, AuthSessionResponse } from './authService'
import { createAuthStore } from './authStore'

const session: AuthSessionResponse = {
  authenticated: true,
  username: 'admin',
  persistent: true,
  expires_at: '2026-08-27T12:00:00Z',
  session_token: 'new-token',
}

function createService(
  overrides: Partial<AuthService> = {},
): AuthService {
  return {
    login: vi.fn().mockResolvedValue(session),
    current: vi.fn().mockResolvedValue({
      ...session,
      session_token: null,
    }),
    refresh: vi.fn().mockResolvedValue(session),
    logout: vi.fn().mockResolvedValue(undefined),
    setSessionToken: vi.fn(),
    ...overrides,
  }
}

describe('auth store', () => {
  it('deduplicates the initial session check', async () => {
    const service = createService()
    const store = createAuthStore(service)

    const [first, second] = await Promise.all([
      store.initialize(),
      store.initialize(),
    ])

    expect(first).toBe(true)
    expect(second).toBe(true)
    expect(service.current).toHaveBeenCalledTimes(1)
    expect(store.status.value).toBe('authenticated')
    expect(store.session.value?.username).toBe('admin')
  })

  it('uses a bearer token in memory for the desktop session', async () => {
    const service = createService()
    const store = createAuthStore(service, {
      rememberDevice: true,
      deviceName: 'Aplicativo desktop',
    })

    await store.login({
      username: 'admin',
      password: 'segredo',
    })

    expect(service.login).toHaveBeenCalledWith({
      username: 'admin',
      password: 'segredo',
      rememberDevice: true,
      deviceName: 'Aplicativo desktop',
    })
    expect(service.setSessionToken).toHaveBeenCalledWith('new-token')
    expect(store.session.value).not.toHaveProperty('session_token')
  })

  it('clears local authentication even when remote logout fails', async () => {
    const service = createService({
      logout: vi.fn().mockRejectedValue(new Error('offline')),
    })
    const store = createAuthStore(service)
    await store.initialize()

    await expect(store.logout()).rejects.toThrow('offline')

    expect(service.setSessionToken).toHaveBeenLastCalledWith(null)
    expect(store.status.value).toBe('anonymous')
    expect(store.session.value).toBeNull()
  })
})

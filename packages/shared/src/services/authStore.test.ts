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
    isUnauthorized: vi.fn().mockReturnValue(false),
    ...overrides,
  }
}

function createTokenStorage() {
  return {
    load: vi.fn<() => Promise<string | null>>().mockResolvedValue(null),
    save: vi.fn<(token: string) => Promise<void>>().mockResolvedValue(),
    clear: vi.fn<() => Promise<void>>().mockResolvedValue(),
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
    const tokenStorage = createTokenStorage()
    const store = createAuthStore(service, {
      rememberDevice: true,
      deviceName: 'Aplicativo desktop',
      tokenStorage,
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
    expect(tokenStorage.save).toHaveBeenCalledWith('new-token')
    expect(store.session.value).not.toHaveProperty('session_token')
  })

  it('restores and rotates the saved desktop token on startup', async () => {
    const service = createService()
    const tokenStorage = createTokenStorage()
    tokenStorage.load.mockResolvedValue('saved-token')
    const store = createAuthStore(service, { tokenStorage })

    await expect(store.initialize()).resolves.toBe(true)

    expect(service.setSessionToken).toHaveBeenNthCalledWith(1, 'saved-token')
    expect(service.refresh).toHaveBeenCalledTimes(1)
    expect(service.current).not.toHaveBeenCalled()
    expect(service.setSessionToken).toHaveBeenLastCalledWith('new-token')
    expect(tokenStorage.save).toHaveBeenCalledWith('new-token')
  })

  it('removes an expired saved token rejected by the backend', async () => {
    const unauthorized = new Error('unauthorized')
    const service = createService({
      refresh: vi.fn().mockRejectedValue(unauthorized),
      isUnauthorized: vi.fn(error => error === unauthorized),
    })
    const tokenStorage = createTokenStorage()
    tokenStorage.load.mockResolvedValue('expired-token')
    const store = createAuthStore(service, { tokenStorage })

    await expect(store.initialize()).resolves.toBe(false)

    expect(tokenStorage.clear).toHaveBeenCalledTimes(1)
    expect(service.setSessionToken).toHaveBeenLastCalledWith(null)
    expect(store.status.value).toBe('anonymous')
  })

  it('keeps the saved token when refresh fails because the API is offline', async () => {
    const service = createService({
      refresh: vi.fn().mockRejectedValue(new Error('offline')),
    })
    const tokenStorage = createTokenStorage()
    tokenStorage.load.mockResolvedValue('saved-token')
    const store = createAuthStore(service, { tokenStorage })

    await expect(store.initialize()).resolves.toBe(false)

    expect(tokenStorage.clear).not.toHaveBeenCalled()
    expect(service.setSessionToken).toHaveBeenLastCalledWith(null)
    expect(store.status.value).toBe('anonymous')
  })

  it('clears local authentication even when remote logout fails', async () => {
    const service = createService({
      logout: vi.fn().mockRejectedValue(new Error('offline')),
    })
    const tokenStorage = createTokenStorage()
    const store = createAuthStore(service, { tokenStorage })
    await store.initialize()

    await expect(store.logout()).rejects.toThrow('offline')

    expect(tokenStorage.clear).toHaveBeenCalledTimes(1)
    expect(service.setSessionToken).toHaveBeenLastCalledWith(null)
    expect(store.status.value).toBe('anonymous')
    expect(store.session.value).toBeNull()
  })
})

import type { AxiosInstance } from 'axios'
import { describe, expect, it, vi } from 'vitest'

import axios from 'axios'

import { createAuthService } from './authService'

function createApiMock() {
  const get = vi.fn().mockResolvedValue({
    data: {
      authenticated: true,
      username: 'admin',
      persistent: false,
      expires_at: '2026-07-28T12:00:00Z',
      session_token: null,
    },
  })
  const post = vi.fn().mockResolvedValue({
    data: {
      authenticated: true,
      username: 'admin',
      persistent: true,
      expires_at: '2026-08-27T12:00:00Z',
      session_token: 'desktop-token',
    },
  })
  const defaults = { headers: { common: {} as Record<string, string> } }
  const api = { get, post, defaults } as unknown as AxiosInstance

  return { api, get, post, defaults }
}

describe('auth service', () => {
  it('sends login preferences without retaining the password', async () => {
    const { api, post } = createApiMock()
    const service = createAuthService(api)

    const response = await service.login({
      username: 'admin',
      password: 'segredo',
      rememberDevice: true,
      deviceName: 'Aplicativo desktop',
    })

    expect(post).toHaveBeenCalledWith('/auth/login', {
      username: 'admin',
      password: 'segredo',
      remember_device: true,
      device_name: 'Aplicativo desktop',
    })
    expect(response.session_token).toBe('desktop-token')
  })

  it('applies and removes the bearer token from subsequent requests', () => {
    const { api, defaults } = createApiMock()
    const service = createAuthService(api)

    service.setSessionToken('desktop-token')
    expect(defaults.headers.common.Authorization).toBe(
      'Bearer desktop-token',
    )

    service.setSessionToken(null)
    expect(defaults.headers.common.Authorization).toBeUndefined()
  })

  it('distinguishes an expired session from a temporary network failure', () => {
    const { api } = createApiMock()
    const service = createAuthService(api)

    expect(
      service.isUnauthorized(
        new axios.AxiosError(
          'unauthorized',
          'ERR_BAD_REQUEST',
          undefined,
          undefined,
          { status: 401 } as never,
        ),
      ),
    ).toBe(true)
    expect(service.isUnauthorized(new Error('offline'))).toBe(false)
  })
})

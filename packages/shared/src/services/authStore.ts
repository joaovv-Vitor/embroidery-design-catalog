import { computed, readonly, ref, shallowRef } from 'vue'

import type {
  AuthService,
  AuthSessionResponse,
} from './authService'

export type AuthStatus =
  | 'idle'
  | 'checking'
  | 'authenticated'
  | 'anonymous'

export interface AuthSession {
  authenticated: true
  username: string
  persistent: boolean
  expiresAt: string
}

export interface LoginCredentials {
  username: string
  password: string
}

export interface AuthStoreOptions {
  rememberDevice?: boolean
  deviceName?: string
}

function publicSession(response: AuthSessionResponse): AuthSession {
  return {
    authenticated: true,
    username: response.username,
    persistent: response.persistent,
    expiresAt: response.expires_at,
  }
}

export function createAuthStore(
  service: AuthService,
  options: AuthStoreOptions = {},
) {
  const status = ref<AuthStatus>('idle')
  const session = shallowRef<AuthSession | null>(null)
  let initializeRequest: Promise<boolean> | null = null

  function accept(response: AuthSessionResponse): void {
    if (response.session_token) {
      service.setSessionToken(response.session_token)
    }
    session.value = publicSession(response)
    status.value = 'authenticated'
  }

  function clearLocalSession(): void {
    service.setSessionToken(null)
    session.value = null
    status.value = 'anonymous'
  }

  async function initialize(): Promise<boolean> {
    if (status.value === 'authenticated') return true
    if (status.value === 'anonymous') return false
    if (initializeRequest) return initializeRequest

    status.value = 'checking'
    initializeRequest = service.current()
      .then((response) => {
        accept(response)
        return true
      })
      .catch(() => {
        clearLocalSession()
        return false
      })
      .finally(() => {
        initializeRequest = null
      })
    return initializeRequest
  }

  async function login(credentials: LoginCredentials): Promise<AuthSession> {
    const response = await service.login({
      ...credentials,
      rememberDevice: options.rememberDevice ?? false,
      deviceName: options.deviceName,
    })
    accept(response)
    return publicSession(response)
  }

  async function logout(): Promise<void> {
    try {
      await service.logout()
    } finally {
      clearLocalSession()
    }
  }

  return {
    status: readonly(status),
    session: readonly(session),
    isAuthenticated: computed(
      () => status.value === 'authenticated',
    ),
    initialize,
    login,
    logout,
    markAnonymous: clearLocalSession,
  }
}

export type AuthStore = ReturnType<typeof createAuthStore>

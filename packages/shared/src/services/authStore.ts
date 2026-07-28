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

export interface AuthTokenStorage {
  load(): Promise<string | null>
  save(token: string): Promise<void>
  clear(): Promise<void>
}

export interface AuthStoreOptions {
  rememberDevice?: boolean
  deviceName?: string
  tokenStorage?: AuthTokenStorage
}

class TokenStorageError extends Error {
  readonly storageCause: unknown

  constructor(cause: unknown) {
    super('Não foi possível proteger a sessão neste dispositivo.')
    this.name = 'TokenStorageError'
    this.storageCause = cause
  }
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

  async function accept(response: AuthSessionResponse): Promise<void> {
    if (response.session_token) {
      service.setSessionToken(response.session_token)
      if (options.tokenStorage) {
        try {
          await options.tokenStorage.save(response.session_token)
        } catch (error) {
          try {
            await service.logout()
          } catch {
            // A sessão local ainda precisa ser removida se a revogação falhar.
          }
          service.setSessionToken(null)
          try {
            await options.tokenStorage.clear()
          } catch {
            // Mantém como causa principal a falha que impediu o armazenamento.
          }
          throw new TokenStorageError(error)
        }
      }
    }
    session.value = publicSession(response)
    status.value = 'authenticated'
  }

  function clearMemorySession(): void {
    service.setSessionToken(null)
    session.value = null
    status.value = 'anonymous'
  }

  async function clearLocalSession(): Promise<void> {
    clearMemorySession()
    await options.tokenStorage?.clear()
  }

  async function restoreSavedSession(): Promise<boolean | null> {
    if (!options.tokenStorage) return null

    let token: string | null
    try {
      token = await options.tokenStorage.load()
    } catch {
      clearMemorySession()
      return false
    }
    if (!token) return null

    service.setSessionToken(token)
    try {
      const response = await service.refresh()
      await accept(response)
      return true
    } catch (error) {
      clearMemorySession()
      if (
        error instanceof TokenStorageError
        || service.isUnauthorized(error)
      ) {
        try {
          await options.tokenStorage.clear()
        } catch {
          // O token rejeitado não volta para a memória nesta execução.
        }
      }
      return false
    }
  }

  async function initialize(): Promise<boolean> {
    if (status.value === 'authenticated') return true
    if (status.value === 'anonymous') return false
    if (initializeRequest) return initializeRequest

    status.value = 'checking'
    initializeRequest = (async () => {
      const restored = await restoreSavedSession()
      if (restored !== null) return restored

      try {
        const response = await service.current()
        await accept(response)
        return true
      } catch {
        clearMemorySession()
        return false
      }
    })()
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
    await accept(response)
    return publicSession(response)
  }

  async function logout(): Promise<void> {
    let failure: unknown
    try {
      await service.logout()
    } catch (error) {
      failure = error
    }

    try {
      await clearLocalSession()
    } catch (error) {
      failure ??= error
    }

    if (failure) throw failure
  }

  function markAnonymous(): void {
    clearMemorySession()
    void options.tokenStorage?.clear().catch(() => {
      // A resposta 401 já invalidou a sessão em memória.
    })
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
    markAnonymous,
  }
}

export type AuthStore = ReturnType<typeof createAuthStore>

import {
  createAuthStore,
  installUnauthorizedInterceptor,
} from '@catalogo-bordados/shared'

import { api } from './api'
import { authService } from './authService'
import { sessionTokenStorage } from '@/platform/sessionTokenStorage'

export const authStore = createAuthStore(authService, {
  rememberDevice: true,
  deviceName: 'Aplicativo desktop',
  tokenStorage: sessionTokenStorage,
})

installUnauthorizedInterceptor(api, authStore.markAnonymous)

import {
  createAuthStore,
  installUnauthorizedInterceptor,
} from '@catalogo-bordados/shared'

import { api } from './api'
import { authService } from './authService'

export const authStore = createAuthStore(authService)

installUnauthorizedInterceptor(api, authStore.markAnonymous)

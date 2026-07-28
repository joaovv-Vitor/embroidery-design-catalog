import { createAuthService } from '@catalogo-bordados/shared'

import { api } from './api'

export const authService = createAuthService(api)

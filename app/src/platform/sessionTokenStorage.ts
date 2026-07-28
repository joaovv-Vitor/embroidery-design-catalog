import { invoke } from '@tauri-apps/api/core'

import type { AuthTokenStorage } from '@catalogo-bordados/shared'

export const sessionTokenStorage: AuthTokenStorage = {
  async load(): Promise<string | null> {
    return invoke<string | null>('load_admin_session_token')
  },

  async save(token: string): Promise<void> {
    await invoke('save_admin_session_token', { token })
  },

  async clear(): Promise<void> {
    await invoke('clear_admin_session_token')
  },
}

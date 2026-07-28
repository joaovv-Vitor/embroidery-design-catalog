import axios from 'axios'

function resolveApiBaseUrl(): string {
  const configuredUrl = import.meta.env.VITE_API_URL?.trim()
  if (configuredUrl) {
    return configuredUrl
  }

  if (import.meta.env.DEV) {
    return 'http://localhost:8000/api/v1'
  }

  return new URL('/api/v1', window.location.origin).toString()
}

export const api = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 30000,
  withCredentials: true,
})

export function apiAssetUrl(path: string | null): string | null {
  if (!path) return null
  if (/^https?:\/\//.test(path)) return path

  const base = api.defaults.baseURL ?? ''
  const origin = new URL(base, window.location.origin).origin
  return new URL(path, origin).toString()
}

export async function loadApiAsset(
  path: string,
  _signal?: AbortSignal,
): Promise<string> {
  const url = apiAssetUrl(path)
  if (!url) throw new Error('O preview informado é inválido.')
  return url
}

export function releaseApiAsset(_url: string): void {
  // O navegador gerencia o ciclo de vida das URLs HTTP e o cache dos previews.
}

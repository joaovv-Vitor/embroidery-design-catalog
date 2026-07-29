import axios from 'axios'

function resolveApiBaseUrl(): string {
  const configuredUrl = import.meta.env.VITE_API_URL?.trim()
  if (configuredUrl) {
    return configuredUrl.replace(/\/$/, '')
  }

  throw new Error('VITE_API_URL não foi configurada para este ambiente.')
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
  signal?: AbortSignal,
): Promise<string> {
  const base = api.defaults.baseURL
  if (!base) throw new Error('A URL da API não está disponível.')

  const apiOrigin = new URL(base, window.location.origin).origin
  const assetUrl = new URL(path, apiOrigin)
  if (assetUrl.origin !== apiOrigin) {
    throw new Error('O preview informado não pertence à API configurada.')
  }

  const response = await api.get<ArrayBuffer>(assetUrl.toString(), {
    responseType: 'arraybuffer',
    signal,
  })
  const responseContentType = response.headers['content-type']
  const contentType = typeof responseContentType === 'string'
    ? responseContentType
    : 'image/png'
  const image = new Blob([response.data], { type: contentType })
  return URL.createObjectURL(image)
}

export function releaseApiAsset(url: string): void {
  if (url.startsWith('blob:')) URL.revokeObjectURL(url)
}

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

describe('desktop API assets', () => {
  beforeEach(() => {
    vi.resetModules()
    vi.stubEnv('VITE_API_URL', 'https://api-matrizes.example/api/v1')
    vi.stubGlobal('window', {
      location: { origin: 'http://tauri.localhost' },
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllEnvs()
    vi.unstubAllGlobals()
  })

  it('loads an authenticated preview as a typed blob from binary data', async () => {
    const { api, loadApiAsset } = await import('../src/services/api')
    const imageBytes = Uint8Array.from([137, 80, 78, 71]).buffer
    const get = vi.spyOn(api, 'get').mockResolvedValue({
      data: imageBytes,
      headers: { 'content-type': 'image/png' },
    })
    const createObjectURL = vi
      .spyOn(URL, 'createObjectURL')
      .mockReturnValue('blob:desktop-preview')
    const signal = new AbortController().signal

    const result = await loadApiAsset('/api/v1/desenhos/42/preview', signal)

    expect(result).toBe('blob:desktop-preview')
    expect(get).toHaveBeenCalledWith(
      'https://api-matrizes.example/api/v1/desenhos/42/preview',
      {
        responseType: 'arraybuffer',
        signal,
      },
    )
    const blob = createObjectURL.mock.calls[0]?.[0]
    expect(blob).toBeInstanceOf(Blob)
    expect(blob?.type).toBe('image/png')
    expect(blob?.size).toBe(4)
  })

  it('rejects a preview hosted outside the configured API', async () => {
    const { api, loadApiAsset } = await import('../src/services/api')
    const get = vi.spyOn(api, 'get')

    await expect(
      loadApiAsset('https://malicious.example/preview.png'),
    ).rejects.toThrow('não pertence à API configurada')
    expect(get).not.toHaveBeenCalled()
  })
})

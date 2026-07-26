import type { AxiosInstance } from 'axios'
import { describe, expect, it, vi } from 'vitest'

import { createCatalogService } from './catalogService'

function createApiMock() {
  const get = vi.fn().mockResolvedValue({ data: [] })
  const post = vi.fn().mockResolvedValue({ data: {} })
  const patch = vi.fn().mockResolvedValue({ data: {} })
  const remove = vi.fn().mockResolvedValue({ data: undefined })
  const api = { get, post, patch, delete: remove } as unknown as AxiosInstance

  return { api, get, post, patch, remove }
}

describe('catalog service tags', () => {
  it('forwards the tag filter to the paginated catalog', async () => {
    const { api, get } = createApiMock()
    const service = createCatalogService(api)

    await service.list({ pagina: 2, tag_id: 5 })

    expect(get).toHaveBeenCalledWith('/catalogo/desenhos', {
      params: { pagina: 2, tag_id: 5 },
    })
  })

  it('uses the tag management endpoints', async () => {
    const { api, get, post, patch, remove } = createApiMock()
    const service = createCatalogService(api)

    await service.tags()
    await service.createTag({ nome: 'Infantil' })
    await service.updateTag(5, { nome: 'Páscoa' })
    await service.deleteTag(5)

    expect(get).toHaveBeenCalledWith('/tags')
    expect(post).toHaveBeenCalledWith('/tags', { nome: 'Infantil' })
    expect(patch).toHaveBeenCalledWith('/tags/5', { nome: 'Páscoa' })
    expect(remove).toHaveBeenCalledWith('/tags/5')
  })

  it('sends tag ids when updating a drawing', async () => {
    const { api, patch } = createApiMock()
    const service = createCatalogService(api)

    await service.updateDesign(18, { tag_ids: [2, 5] })

    expect(patch).toHaveBeenCalledWith('/desenhos/18', { tag_ids: [2, 5] })
  })
})

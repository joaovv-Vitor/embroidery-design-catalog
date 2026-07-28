import type { AxiosInstance } from 'axios'
import { describe, expect, it, vi } from 'vitest'

import { createCatalogService } from './catalogService'

function createApiMock() {
  const get = vi.fn().mockResolvedValue({ data: [] })
  const patch = vi.fn().mockResolvedValue({ data: {} })
  const api = { get, patch } as unknown as AxiosInstance

  return { api, get, patch }
}

describe('catalog service', () => {
  it('forwards category and pagination filters to the catalog', async () => {
    const { api, get } = createApiMock()
    const service = createCatalogService(api)

    await service.list({ pagina: 2, categoria_id: 5 })

    expect(get).toHaveBeenCalledWith('/catalogo/desenhos', {
      params: { pagina: 2, categoria_id: 5 },
    })
  })

  it('forwards the uncategorized filter with text search', async () => {
    const { api, get } = createApiMock()
    const service = createCatalogService(api)

    await service.list({ busca: 'flor', sem_categoria: true })

    expect(get).toHaveBeenCalledWith('/catalogo/desenhos', {
      params: { busca: 'flor', sem_categoria: true },
    })
  })

  it('sends the category when updating a drawing', async () => {
    const { api, patch } = createApiMock()
    const service = createCatalogService(api)

    await service.updateDesign(18, { categoria_id: 5 })

    expect(patch).toHaveBeenCalledWith('/desenhos/18', { categoria_id: 5 })
  })

  it('sends selected drawings to the bulk category endpoint', async () => {
    const { api, patch } = createApiMock()
    const service = createCatalogService(api)

    await service.categorizeMany([4, 8, 15], 5)

    expect(patch).toHaveBeenCalledWith('/desenhos/categoria-em-lote', {
      desenho_ids: [4, 8, 15],
      categoria_id: 5,
    })
  })
})

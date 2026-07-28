import type { AxiosInstance } from 'axios'
import { describe, expect, it, vi } from 'vitest'

import { createCatalogService } from './catalogService'

function createApiMock() {
  const get = vi.fn().mockResolvedValue({ data: [] })
  const post = vi.fn().mockResolvedValue({ data: {}, headers: {} })
  const patch = vi.fn().mockResolvedValue({ data: {} })
  const api = { get, post, patch } as unknown as AxiosInstance

  return { api, get, post, patch }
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

  it('sends selected matrices and the group name to the grouping endpoint', async () => {
    const { api, post } = createApiMock()
    const service = createCatalogService(api)

    await service.groupMatrices([4, 8, 15], 'Ursinha floral')

    expect(post).toHaveBeenCalledWith('/desenhos/agrupar', {
      matriz_ids: [4, 8, 15],
      nome: 'Ursinha floral',
    })
  })

  it('loads grouping details in a single request', async () => {
    const { api, post } = createApiMock()
    const service = createCatalogService(api)

    await service.prepareGrouping([4, 8, 15])

    expect(post).toHaveBeenCalledWith('/desenhos/agrupar/preparar', {
      desenho_ids: [4, 8, 15],
    })
  })

  it('requests a ZIP with only the selected matrices', async () => {
    const { api, post } = createApiMock()
    const service = createCatalogService(api)

    await service.downloadMatricesZip(9, [4, 8])

    expect(post).toHaveBeenCalledWith(
      '/desenhos/9/download-zip',
      { matriz_ids: [4, 8] },
      { responseType: 'blob' },
    )
  })

  it('requests ungrouping by grouped design ID', async () => {
    const { api, post } = createApiMock()
    const service = createCatalogService(api)

    await service.ungroupDesign(9)

    expect(post).toHaveBeenCalledWith('/desenhos/9/desagrupar')
  })
})

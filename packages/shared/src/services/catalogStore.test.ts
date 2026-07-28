import { describe, expect, it, vi } from 'vitest'

import { createCatalogStore, createLatestRequestGuard } from './catalogStore'

const catalogResponse = {
  itens: [],
  total: 0,
  pagina: 1,
  por_pagina: 12,
  total_paginas: 0,
  tem_mais: false,
}

describe('catalog store', () => {
  it('deduplicates and caches identical catalog requests', async () => {
    const list = vi.fn().mockResolvedValue(catalogResponse)
    const store = createCatalogStore({ list, categories: vi.fn(), tags: vi.fn() })

    const [first, second] = await Promise.all([
      store.getCatalog({ busca: 'flor' }),
      store.getCatalog({ busca: ' flor ' }),
    ])
    const third = await store.getCatalog({ busca: 'flor' })

    expect(list).toHaveBeenCalledTimes(1)
    expect(first).toBe(catalogResponse)
    expect(second).toBe(catalogResponse)
    expect(third).toBe(catalogResponse)
  })

  it('uses separate cache entries for distinct filters and invalidates them', async () => {
    const list = vi.fn().mockResolvedValue(catalogResponse)
    const store = createCatalogStore({ list, categories: vi.fn(), tags: vi.fn() })

    await store.getCatalog({ tag_id: 1 })
    await store.getCatalog({ tag_id: 2 })
    store.invalidateCatalog()
    await store.getCatalog({ tag_id: 1 })

    expect(list).toHaveBeenCalledTimes(3)
  })

  it('caches categories until they are invalidated', async () => {
    const categories = vi.fn().mockResolvedValue([{ id: 1, nome: 'Flores', cor: null, icone: null, criado_em: '' }])
    const store = createCatalogStore({ list: vi.fn(), categories, tags: vi.fn() })

    await store.getCategories()
    await store.getCategories()
    store.invalidateCategories()
    await store.getCategories()

    expect(categories).toHaveBeenCalledTimes(2)
  })

  it('caches tags and invalidates tag-dependent catalog data', async () => {
    const list = vi.fn().mockResolvedValue(catalogResponse)
    const tags = vi.fn().mockResolvedValue([{ id: 1, nome: 'Infantil', criado_em: '' }])
    const store = createCatalogStore({ list, categories: vi.fn(), tags })

    await store.getTags()
    await store.getTags()
    await store.getCatalog({ tag_id: 1 })
    store.invalidateTags()
    await store.getTags()
    await store.getCatalog({ tag_id: 1 })

    expect(tags).toHaveBeenCalledTimes(2)
    expect(list).toHaveBeenCalledTimes(2)
  })

  it('updates categories without discarding the cached catalog', async () => {
    const response = {
      ...catalogResponse,
      itens: [{
        id: 1,
        nome: 'Rosa',
        favorito: false,
        categoria: { id: 1, nome: 'Flores', cor: null, icone: null },
        tags: [],
        preview_url: null,
      }],
    }
    const list = vi.fn().mockResolvedValue(response)
    const categories = vi.fn().mockResolvedValue([
      { id: 1, nome: 'Flores', cor: null, icone: null, criado_em: '' },
    ])
    const store = createCatalogStore({ list, categories, tags: vi.fn() })

    await store.getCategories()
    const firstCatalog = await store.getCatalog({})
    store.upsertCategory({ id: 1, nome: 'Florais', cor: '#ffffff', icone: null, criado_em: '' })
    const secondCatalog = await store.getCatalog({})

    expect(list).toHaveBeenCalledTimes(1)
    expect(categories).toHaveBeenCalledTimes(1)
    expect(firstCatalog.itens[0]?.categoria?.nome).toBe('Florais')
    expect(secondCatalog.itens[0]?.categoria?.nome).toBe('Florais')
  })

  it('updates tags without discarding the cached catalog', async () => {
    const response = {
      ...catalogResponse,
      itens: [{
        id: 1,
        nome: 'Coelho',
        favorito: false,
        categoria: null,
        tags: [{ id: 1, nome: 'Infantil' }],
        preview_url: null,
      }],
    }
    const list = vi.fn().mockResolvedValue(response)
    const tags = vi.fn().mockResolvedValue([{ id: 1, nome: 'Infantil', criado_em: '' }])
    const store = createCatalogStore({ list, categories: vi.fn(), tags })

    await store.getTags()
    const firstCatalog = await store.getCatalog({})
    store.upsertTag({ id: 1, nome: 'Crianças', criado_em: '' })
    const secondCatalog = await store.getCatalog({})

    expect(list).toHaveBeenCalledTimes(1)
    expect(tags).toHaveBeenCalledTimes(1)
    expect(firstCatalog.itens[0]?.tags[0]?.nome).toBe('Crianças')
    expect(secondCatalog.itens[0]?.tags[0]?.nome).toBe('Crianças')
  })

  it('identifies late catalog responses after a newer request starts', () => {
    const guard = createLatestRequestGuard()
    const firstRequest = guard.start()
    const secondRequest = guard.start()

    expect(guard.isCurrent(firstRequest)).toBe(false)
    expect(guard.isCurrent(secondRequest)).toBe(true)
    guard.cancel()
    expect(guard.isCurrent(secondRequest)).toBe(false)
  })
})

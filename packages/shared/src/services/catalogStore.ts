import type { CatalogParams } from './catalogService'
import type {
  CatalogoResponse,
  Categoria,
  CategoriaDetalhe,
  DesenhoCard,
  Tag,
  TagResumo,
} from '../types/api'

export interface CatalogDataSource {
  list: (params: CatalogParams) => Promise<CatalogoResponse>
  categories: () => Promise<Categoria[]>
  tags: () => Promise<Tag[]>
}

function catalogCacheKey(params: CatalogParams): string {
  return JSON.stringify({
    busca: params.busca?.trim() || undefined,
    categoria_id: params.categoria_id,
    tag_id: params.tag_id,
    somente_favoritos: params.somente_favoritos || undefined,
    favorito: params.favorito,
    ordenar_por: params.ordenar_por || 'criado_em',
    ordem: params.ordem || 'desc',
    pagina: params.pagina || 1,
    por_pagina: params.por_pagina || 12,
  })
}

function replaceCategoryInCard(card: DesenhoCard, category: CategoriaDetalhe): void {
  if (card.categoria?.id === category.id) card.categoria = { ...category }
}

function removeCategoryFromCard(card: DesenhoCard, categoryId: number): void {
  if (card.categoria?.id === categoryId) card.categoria = null
}

function replaceTagInCard(card: DesenhoCard, tag: TagResumo): void {
  card.tags = card.tags.map((current) => current.id === tag.id ? { ...tag } : current)
}

function removeTagFromCard(card: DesenhoCard, tagId: number): void {
  card.tags = card.tags.filter((tag) => tag.id !== tagId)
}

export function createLatestRequestGuard() {
  let latestRequest = 0

  return {
    start(): number {
      latestRequest += 1
      return latestRequest
    },
    isCurrent(request: number): boolean {
      return request === latestRequest
    },
    cancel(): void {
      latestRequest += 1
    },
  }
}

export function createCatalogStore(source: CatalogDataSource) {
  const catalogCache = new Map<string, CatalogoResponse>()
  const catalogRequests = new Map<string, Promise<CatalogoResponse>>()
  let categoriesCache: Categoria[] | null = null
  let categoriesRequest: Promise<Categoria[]> | null = null
  let tagsCache: Tag[] | null = null
  let tagsRequest: Promise<Tag[]> | null = null

  async function getCatalog(params: CatalogParams): Promise<CatalogoResponse> {
    const key = catalogCacheKey(params)
    const cached = catalogCache.get(key)
    if (cached) return cached

    const inFlight = catalogRequests.get(key)
    if (inFlight) return inFlight

    const request = source.list(params)
      .then((response) => {
        catalogCache.set(key, response)
        return response
      })
      .finally(() => {
        catalogRequests.delete(key)
      })
    catalogRequests.set(key, request)
    return request
  }

  async function getCategories(): Promise<Categoria[]> {
    if (categoriesCache) return categoriesCache
    if (categoriesRequest) return categoriesRequest

    categoriesRequest = source.categories()
      .then((categories) => {
        categoriesCache = categories
        return categories
      })
      .finally(() => {
        categoriesRequest = null
      })
    return categoriesRequest
  }

  async function getTags(): Promise<Tag[]> {
    if (tagsCache) return tagsCache
    if (tagsRequest) return tagsRequest

    tagsRequest = source.tags()
      .then((tags) => {
        tagsCache = tags
        return tags
      })
      .finally(() => {
        tagsRequest = null
      })
    return tagsRequest
  }

  return {
    getCatalog,
    getCategories,
    getTags,
    upsertCategory(category: Categoria): void {
      if (categoriesCache) {
        categoriesCache = [...categoriesCache.filter((current) => current.id !== category.id), category]
          .sort((left, right) => left.nome.localeCompare(right.nome, 'pt-BR'))
      }
      catalogCache.forEach((response) => {
        response.itens.forEach((card) => replaceCategoryInCard(card, category))
      })
    },
    removeCategory(categoryId: number): void {
      if (categoriesCache) {
        categoriesCache = categoriesCache.filter((category) => category.id !== categoryId)
      }
      catalogCache.forEach((response) => {
        response.itens.forEach((card) => removeCategoryFromCard(card, categoryId))
      })
    },
    upsertTag(tag: Tag): void {
      if (tagsCache) {
        tagsCache = [...tagsCache.filter((current) => current.id !== tag.id), tag]
          .sort((left, right) => left.nome.localeCompare(right.nome, 'pt-BR'))
      }
      catalogCache.forEach((response) => {
        response.itens.forEach((card) => replaceTagInCard(card, tag))
      })
    },
    removeTag(tagId: number): void {
      if (tagsCache) tagsCache = tagsCache.filter((tag) => tag.id !== tagId)
      catalogCache.forEach((response) => {
        response.itens.forEach((card) => removeTagFromCard(card, tagId))
      })
    },
    invalidateCatalog(): void {
      catalogCache.clear()
    },
    invalidateCategories(): void {
      categoriesCache = null
    },
    invalidateTags(): void {
      tagsCache = null
      catalogCache.clear()
    },
    invalidateAll(): void {
      catalogCache.clear()
      categoriesCache = null
      tagsCache = null
    },
  }
}

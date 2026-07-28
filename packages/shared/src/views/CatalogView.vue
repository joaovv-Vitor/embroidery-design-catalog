<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Combine,
  FolderOpen,
  FolderInput,
  GalleryHorizontalEnd,
  ListChecks,
  RefreshCw,
  Search,
  Star,
  Upload,
  X,
} from 'lucide-vue-next'

import type { Categoria, DesenhoCard, DesenhoDetalhe, VitrineCriada } from '@catalogo-bordados/shared'
import { apiErrorMessage, createLatestRequestGuard } from '@catalogo-bordados/shared'
import { catalogService } from '@catalogo-runtime/services/catalogService'
import { catalogStore } from '@catalogo-runtime/services/catalogStore'
import { showcaseService } from '@catalogo-runtime/services/showcaseService'
import { copyText, shareOnWhatsApp } from '@catalogo-runtime/utils/share'

import BulkCategoryModal from '../components/catalog/BulkCategoryModal.vue'
import DesignCard from '../components/catalog/DesignCard.vue'
import DesignEditModal from '../components/catalog/DesignEditModal.vue'
import DesignModal from '../components/catalog/DesignModal.vue'
import GroupDesignsModal from '../components/catalog/GroupDesignsModal.vue'
import RemovalConfirmModal from '../components/catalog/RemovalConfirmModal.vue'
import UngroupConfirmModal from '../components/catalog/UngroupConfirmModal.vue'
import ShowcaseCreateModal from '../components/showcase/ShowcaseCreateModal.vue'
import ShowcaseCreatedModal from '../components/showcase/ShowcaseCreatedModal.vue'
import LoadingSpinner from '../components/ui/LoadingSpinner.vue'
import { catalogPageSizeForWidth } from '../utils/catalogPresentation'

const SEARCH_DEBOUNCE_MS = 300
const LOAD_MORE_ROOT_MARGIN = '500px 0px'

const router = useRouter()
const catalogPageSize = catalogPageSizeForWidth(window.innerWidth)
const items = ref<DesenhoCard[]>([])
const categories = ref<Categoria[]>([])
const total = ref(0)
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const loadMoreError = ref('')
const query = ref('')
const selectedCategory = ref<number | null>(null)
const uncategorizedOnly = ref(false)
const favoritesOnly = ref(false)
const detail = ref<DesenhoDetalhe | null>(null)
const detailLoading = ref(false)
const editingDetail = ref(false)
const confirmingRemoval = ref(false)
const confirmingUngroup = ref(false)
const removalLoading = ref(false)
const removalError = ref('')
const ungroupLoading = ref(false)
const ungroupError = ref('')
const favoritePendingIds = ref<Set<number>>(new Set())
const favoriteFeedback = ref('')
const selectionMode = ref(false)
const selected = ref<Map<number, DesenhoCard>>(new Map())
const bulkCategoryId = ref('')
const bulkCategoryModalOpen = ref(false)
const bulkCategoryLoading = ref(false)
const bulkCategoryError = ref('')
const bulkCategoryUpdatedCount = ref<number | null>(null)
const bulkCategoryFailures = ref<Array<{
  desenho_id: number
  nome: string
  motivo: string
}>>([])
const bulkCategoryRequestedCount = ref(0)
const groupModalOpen = ref(false)
const groupCandidates = ref<DesenhoDetalhe[]>([])
const groupPreparing = ref(false)
const groupLoading = ref(false)
const groupError = ref('')
const creatingShowcase = ref(false)
const createModalOpen = ref(false)
const createError = ref('')
const createdShowcase = ref<VitrineCriada | null>(null)
const shareFeedback = ref('')
const page = ref(1)
const hasMore = ref(false)
const loadMoreSentinel = ref<HTMLElement | null>(null)
const selectionEntryButton = ref<HTMLElement | null>(null)
const showFloatingSelectionButton = ref(false)

let searchTimer: number | undefined
let feedbackTimer: number | undefined
let loadMoreObserver: IntersectionObserver | null = null
let selectionEntryObserver: IntersectionObserver | null = null
let groupPreparationId = 0
const catalogRequestGuard = createLatestRequestGuard()

const visibleItems = computed(() => items.value)
const visibleTotal = computed(() => total.value)
const resultLabel = computed(() => {
  if (uncategorizedOnly.value) {
    return visibleTotal.value === 1 ? 'matriz sem categoria' : 'matrizes sem categoria'
  }
  return visibleTotal.value === 1 ? 'desenho encontrado' : 'desenhos encontrados'
})
const showAllCategorizedMessage = computed(() =>
  uncategorizedOnly.value
  && !query.value.trim()
  && !favoritesOnly.value,
)

const selectedDesigns = computed(() => Array.from(selected.value.values()))
const canGroupSelection = computed(() =>
  selectedDesigns.value.length >= 2
  && selectedDesigns.value.every((design) => !design.agrupado),
)
const bulkSelectedCategory = computed(() =>
  categories.value.find((category) => category.id === Number(bulkCategoryId.value)) ?? null,
)

const hasActiveFilters = computed(() =>
  Boolean(
    query.value.trim()
    || favoritesOnly.value
    || selectedCategory.value !== null
    || uncategorizedOnly.value
  ),
)

async function loadCatalog(): Promise<void> {
  const requestId = catalogRequestGuard.start()
  loading.value = true
  loadingMore.value = false
  error.value = ''
  loadMoreError.value = ''

  try {
    const result = await catalogStore.getCatalog({
      busca: query.value.trim() || undefined,
      categoria_id: selectedCategory.value ?? undefined,
      sem_categoria: uncategorizedOnly.value || undefined,
      somente_favoritos: favoritesOnly.value || undefined,
      pagina: 1,
      por_pagina: catalogPageSize,
    })

    if (!catalogRequestGuard.isCurrent(requestId)) return
    items.value = result.itens
    total.value = result.total
    page.value = result.pagina
    hasMore.value = result.tem_mais
  } catch (requestError) {
    if (!catalogRequestGuard.isCurrent(requestId)) return
    error.value = apiErrorMessage(requestError, 'Não foi possível carregar seu catálogo.')
  } finally {
    if (catalogRequestGuard.isCurrent(requestId)) loading.value = false
  }
}

async function loadMore(): Promise<void> {
  if (loading.value || loadingMore.value || !hasMore.value) return

  const requestId = catalogRequestGuard.start()
  loadingMore.value = true
  loadMoreError.value = ''

  try {
    const result = await catalogStore.getCatalog({
      busca: query.value.trim() || undefined,
      categoria_id: selectedCategory.value ?? undefined,
      sem_categoria: uncategorizedOnly.value || undefined,
      somente_favoritos: favoritesOnly.value || undefined,
      pagina: page.value + 1,
      por_pagina: catalogPageSize,
    })

    if (!catalogRequestGuard.isCurrent(requestId)) return
    const existingIds = new Set(items.value.map((item) => item.id))
    items.value = [...items.value, ...result.itens.filter((item) => !existingIds.has(item.id))]
    page.value = result.pagina
    hasMore.value = result.tem_mais
  } catch (requestError) {
    if (!catalogRequestGuard.isCurrent(requestId)) return
    loadMoreError.value = apiErrorMessage(requestError, 'Não foi possível carregar mais desenhos.')
  } finally {
    if (catalogRequestGuard.isCurrent(requestId)) loadingMore.value = false
  }
}

function syncLoadMoreObserver(): void {
  loadMoreObserver?.disconnect()
  if (
    !loadMoreObserver
    || !loadMoreSentinel.value
    || loading.value
    || loadingMore.value
    || !hasMore.value
    || Boolean(loadMoreError.value)
  ) return

  loadMoreObserver.observe(loadMoreSentinel.value)
}

function syncSelectionEntryObserver(): void {
  selectionEntryObserver?.disconnect()
  if (selectionEntryButton.value) {
    selectionEntryObserver?.observe(selectionEntryButton.value)
  }
}

async function loadCategories(): Promise<void> {
  try {
    categories.value = await catalogStore.getCategories()
  } catch {
    // A pesquisa continua disponível mesmo quando as categorias não carregam.
  }
}

function scheduleSearch(): void {
  catalogRequestGuard.cancel()
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(loadCatalog, SEARCH_DEBOUNCE_MS)
}

function clearSearch(): void {
  query.value = ''
}

function selectAll(): void {
  selectedCategory.value = null
  uncategorizedOnly.value = false
  favoritesOnly.value = false
}

function selectCategory(categoryId: number): void {
  selectedCategory.value = categoryId
  uncategorizedOnly.value = false
}

function selectUncategorized(): void {
  selectedCategory.value = null
  uncategorizedOnly.value = true
}

function toggleFavoritesFilter(): void {
  favoritesOnly.value = !favoritesOnly.value
}

function startSelection(): void {
  selectionMode.value = true
  bulkCategoryId.value = ''
  bulkCategoryUpdatedCount.value = null
  bulkCategoryFailures.value = []
  closeDetail()
}

function cancelSelection(): void {
  selectionMode.value = false
  selected.value = new Map()
  bulkCategoryId.value = ''
  bulkCategoryModalOpen.value = false
  bulkCategoryError.value = ''
  bulkCategoryUpdatedCount.value = null
  bulkCategoryFailures.value = []
  createModalOpen.value = false
  createError.value = ''
  closeGroupModal()
}

function toggleSelection(design: DesenhoCard): void {
  const next = new Map(selected.value)
  if (next.has(design.id)) next.delete(design.id)
  else next.set(design.id, design)
  selected.value = next
}

function removeSelection(id: number): void {
  const next = new Map(selected.value)
  next.delete(id)
  selected.value = next
}

function openCreateShowcase(): void {
  if (!selectedDesigns.value.length) return
  createError.value = ''
  createModalOpen.value = true
}

function openBulkCategoryConfirmation(): void {
  if (!selectedDesigns.value.length || bulkSelectedCategory.value === null) return
  bulkCategoryRequestedCount.value = selectedDesigns.value.length
  bulkCategoryError.value = ''
  bulkCategoryUpdatedCount.value = null
  bulkCategoryFailures.value = []
  bulkCategoryModalOpen.value = true
}

function closeBulkCategoryModal(): void {
  if (bulkCategoryLoading.value) return
  bulkCategoryModalOpen.value = false
  bulkCategoryError.value = ''
  bulkCategoryUpdatedCount.value = null
  bulkCategoryFailures.value = []
}

async function openGroupConfirmation(): Promise<void> {
  if (!canGroupSelection.value) return

  const preparationId = ++groupPreparationId
  groupModalOpen.value = true
  groupCandidates.value = []
  groupPreparing.value = true
  groupError.value = ''

  try {
    const candidates = await catalogService.prepareGrouping(
      selectedDesigns.value.map((design) => design.id),
    )
    if (preparationId !== groupPreparationId || !groupModalOpen.value) return
    groupCandidates.value = candidates
  } catch (requestError) {
    if (preparationId !== groupPreparationId || !groupModalOpen.value) return
    groupError.value = apiErrorMessage(
      requestError,
      'Não foi possível carregar as informações das matrizes.',
    )
  } finally {
    if (preparationId === groupPreparationId) groupPreparing.value = false
  }
}

function closeGroupModal(): void {
  if (groupLoading.value) return
  groupPreparationId += 1
  groupModalOpen.value = false
  groupCandidates.value = []
  groupPreparing.value = false
  groupError.value = ''
}

function formatGroupSize(widthMm: number, heightMm: number): string {
  const number = (value: number) =>
    new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value / 10)
  const width = number(widthMm)
  const height = number(heightMm)
  return width === height ? `${width} cm` : `${width} × ${height} cm`
}

async function applyGrouping(name: string): Promise<void> {
  const candidates = groupCandidates.value
  const matrixIds = candidates.flatMap((design) => design.matrizes.map((matrix) => matrix.id))
  if (matrixIds.length < 2) return

  groupLoading.value = true
  groupError.value = ''

  try {
    const result = await catalogService.groupMatrices(matrixIds, name)
    const originalIds = new Set(result.desenho_ids_originais)
    const originalCards = items.value.filter((item) => originalIds.has(item.id))
    const categories = originalCards.map((item) => item.categoria)
    const commonCategory = categories.every(
      (category) => category?.id === categories[0]?.id,
    )
      ? categories[0] ?? null
      : null
    const groupedCard: DesenhoCard = {
      id: result.desenho_id,
      nome: result.nome,
      favorito: originalCards.some((item) => item.favorito),
      categoria: commonCategory,
      preview_url: originalCards.find((item) => item.preview_url)?.preview_url ?? null,
      agrupado: true,
      quantidade_variacoes: result.quantidade_variacoes,
      tamanhos_disponiveis: Array.from(
        new Set(
          candidates.flatMap((design) =>
            design.matrizes.map((matrix) =>
              formatGroupSize(matrix.largura_mm, matrix.altura_mm),
            ),
          ),
        ),
      ),
    }
    const firstIndex = items.value.findIndex((item) => originalIds.has(item.id))
    const remainingItems = items.value.filter((item) => !originalIds.has(item.id))
    remainingItems.splice(Math.max(0, firstIndex), 0, groupedCard)
    items.value = remainingItems
    total.value = Math.max(0, total.value - originalCards.length + 1)
    hasMore.value = items.value.length < total.value
    catalogStore.invalidateCatalog()

    groupModalOpen.value = false
    groupCandidates.value = []
    selectionMode.value = false
    selected.value = new Map()
    showFavoriteFeedback(
      `${result.quantidade_variacoes} matrizes agrupadas em “${result.nome}”.`,
    )
  } catch (requestError) {
    groupError.value = apiErrorMessage(
      requestError,
      'Não foi possível agrupar as matrizes selecionadas.',
    )
  } finally {
    groupLoading.value = false
  }
}

async function applyBulkCategory(): Promise<void> {
  const category = bulkSelectedCategory.value
  if (category === null || !selectedDesigns.value.length) return

  const selectionSnapshot = new Map(selected.value)
  bulkCategoryLoading.value = true
  bulkCategoryError.value = ''

  try {
    const result = await catalogService.categorizeMany(
      Array.from(selectionSnapshot.keys()),
      category.id,
    )
    const updatedIds = new Set(result.desenho_ids_atualizados)
    const updatedCategory = {
      id: category.id,
      nome: category.nome,
      cor: category.cor,
      icone: category.icone,
    }
    const updatedItems: DesenhoCard[] = []
    let removedCount = 0

    for (const item of items.value) {
      if (!updatedIds.has(item.id)) {
        updatedItems.push(item)
        continue
      }

      const updatedItem = { ...item, categoria: updatedCategory }
      if (matchesCurrentFilters(updatedItem)) updatedItems.push(updatedItem)
      else removedCount += 1
    }

    items.value = updatedItems
    total.value = Math.max(0, total.value - removedCount)
    hasMore.value = items.value.length < total.value
    catalogStore.invalidateCatalog()

    const remainingSelection = new Map(selected.value)
    for (const desenhoId of updatedIds) remainingSelection.delete(desenhoId)
    selected.value = remainingSelection

    bulkCategoryUpdatedCount.value = result.atualizados
    bulkCategoryFailures.value = result.falhas.map((failure) => ({
      ...failure,
      nome: selectionSnapshot.get(failure.desenho_id)?.nome ?? `Matriz #${failure.desenho_id}`,
    }))

    if (!result.falhas.length) selectionMode.value = false

    if (removedCount > 0 && hasMore.value) {
      page.value = 0
      void loadMore()
    }
  } catch (requestError) {
    bulkCategoryError.value = apiErrorMessage(
      requestError,
      'Não foi possível aplicar a categoria às matrizes selecionadas.',
    )
  } finally {
    bulkCategoryLoading.value = false
  }
}

async function createShowcase(data: { titulo?: string; nome_cliente?: string | null }): Promise<void> {
  if (!selectedDesigns.value.length) return
  creatingShowcase.value = true
  createError.value = ''
  try {
    createdShowcase.value = await showcaseService.create({
      desenho_ids: selectedDesigns.value.map((design) => design.id),
      ...data,
    })
    createModalOpen.value = false
    selectionMode.value = false
    selected.value = new Map()
  } catch (requestError) {
    createError.value = apiErrorMessage(requestError, 'Não foi possível criar a vitrine.')
  } finally {
    creatingShowcase.value = false
  }
}

async function copyCreatedLink(): Promise<void> {
  if (!createdShowcase.value) return
  try {
    await copyText(createdShowcase.value.link_publico)
    shareFeedback.value = 'Link copiado.'
  } catch (copyError) {
    shareFeedback.value = apiErrorMessage(copyError, 'Não foi possível copiar o link.')
  }
}

function shareCreatedOnWhatsApp(): void {
  if (!createdShowcase.value) return
  shareOnWhatsApp(createdShowcase.value.titulo, createdShowcase.value.link_publico)
}

async function toggleFavorite(design: DesenhoCard | DesenhoDetalhe): Promise<void> {
  if (favoritePendingIds.value.has(design.id)) return

  const previousValue = design.favorito
  const newValue = !previousValue
  const catalogCard = items.value.find((item) => item.id === design.id)
  const openDetail = detail.value?.id === design.id ? detail.value : null

  favoritePendingIds.value = new Set(favoritePendingIds.value).add(design.id)
  favoriteFeedback.value = ''

  design.favorito = newValue
  if (catalogCard) catalogCard.favorito = newValue
  if (openDetail) openDetail.favorito = newValue

  try {
    await catalogService.favorite(design.id, newValue)
    catalogStore.invalidateCatalog()
    if (favoritesOnly.value && previousValue) {
      items.value = items.value.filter((item) => item.id !== design.id)
      total.value = Math.max(0, total.value - 1)
      hasMore.value = items.value.length < total.value
    }
    showFavoriteFeedback(newValue ? 'Desenho adicionado aos favoritos.' : 'Desenho removido dos favoritos.')
  } catch (requestError) {
    design.favorito = previousValue
    if (catalogCard) catalogCard.favorito = previousValue
    if (openDetail) openDetail.favorito = previousValue
    showFavoriteFeedback(apiErrorMessage(requestError, 'Não foi possível atualizar o favorito.'))
  } finally {
    const pendingIds = new Set(favoritePendingIds.value)
    pendingIds.delete(design.id)
    favoritePendingIds.value = pendingIds
  }
}

function showFavoriteFeedback(message: string): void {
  window.clearTimeout(feedbackTimer)
  favoriteFeedback.value = message
  feedbackTimer = window.setTimeout(() => {
    favoriteFeedback.value = ''
  }, 3000)
}

async function openDetail(id: number): Promise<void> {
  detailLoading.value = true
  editingDetail.value = false
  try {
    detail.value = await catalogService.detail(id)
  } catch (detailError) {
    error.value = apiErrorMessage(detailError, 'Não foi possível abrir os detalhes.')
  } finally {
    detailLoading.value = false
  }
}

function closeDetail(): void {
  editingDetail.value = false
  confirmingRemoval.value = false
  confirmingUngroup.value = false
  ungroupError.value = ''
  detail.value = null
}

function matchesCurrentFilters(design: DesenhoCard): boolean {
  const normalizedQuery = query.value.trim().toLocaleLowerCase('pt-BR')
  const matchesQuery = !normalizedQuery
    || design.nome.toLocaleLowerCase('pt-BR').includes(normalizedQuery)
    || design.categoria?.nome.toLocaleLowerCase('pt-BR').includes(normalizedQuery)

  return Boolean(
    matchesQuery
    && (!favoritesOnly.value || design.favorito)
    && (selectedCategory.value === null || design.categoria?.id === selectedCategory.value)
    && (!uncategorizedOnly.value || design.categoria === null),
  )
}

async function moveDetailToTrash(): Promise<void> {
  if (!detail.value) return
  removalLoading.value = true
  removalError.value = ''

  try {
    const designId = detail.value.id
    await catalogService.moveToTrash(designId)
    catalogStore.invalidateCatalog()
    items.value = items.value.filter((item) => item.id !== designId)
    total.value = Math.max(0, total.value - 1)
    hasMore.value = items.value.length < total.value
    closeDetail()
    showFavoriteFeedback('Desenho movido para a lixeira.')
  } catch (requestError) {
    removalError.value = apiErrorMessage(requestError, 'Não foi possível mover o desenho para a lixeira.')
  } finally {
    removalLoading.value = false
  }
}

async function ungroupDetail(): Promise<void> {
  if (!detail.value?.agrupado) return
  const designName = detail.value.nome
  const variationCount = detail.value.matrizes.length
  ungroupLoading.value = true
  ungroupError.value = ''

  try {
    await catalogService.ungroupDesign(detail.value.id)
    catalogStore.invalidateCatalog()
    closeDetail()
    await loadCatalog()
    showFavoriteFeedback(
      `${designName} foi separado em ${variationCount} ${variationCount === 1 ? 'matriz' : 'matrizes'}.`,
    )
  } catch (requestError) {
    ungroupError.value = apiErrorMessage(
      requestError,
      'Não foi possível desfazer o agrupamento.',
    )
  } finally {
    ungroupLoading.value = false
  }
}

async function handleEditSaved(): Promise<void> {
  if (!detail.value) return
  const designId = detail.value.id
  editingDetail.value = false
  catalogStore.invalidateCatalog()
  await openDetail(designId)
  if (!detail.value) return

  const updatedDetail = detail.value
  const updatedCard: DesenhoCard = {
    id: updatedDetail.id,
    nome: updatedDetail.nome,
    favorito: updatedDetail.favorito,
    categoria: updatedDetail.categoria,
    preview_url: updatedDetail.preview_url,
    agrupado: updatedDetail.agrupado,
    quantidade_variacoes: updatedDetail.quantidade_variacoes,
    tamanhos_disponiveis: updatedDetail.tamanhos_disponiveis,
  }

  if (matchesCurrentFilters(updatedCard)) {
    items.value = items.value.map((item) => item.id === designId ? updatedCard : item)
  } else {
    items.value = items.value.filter((item) => item.id !== designId)
    total.value = Math.max(0, total.value - 1)
    hasMore.value = items.value.length < total.value
  }
}

watch(query, scheduleSearch)
watch([favoritesOnly, selectedCategory, uncategorizedOnly], loadCatalog)
watch(loadMoreSentinel, syncLoadMoreObserver)
watch(selectionEntryButton, syncSelectionEntryObserver)
watch([hasMore, loading, loadingMore], async () => {
  await nextTick()
  syncLoadMoreObserver()
})

onMounted(() => {
  if ('IntersectionObserver' in window) {
    loadMoreObserver = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return
        loadMoreObserver?.disconnect()
        void loadMore()
      },
      { rootMargin: LOAD_MORE_ROOT_MARGIN },
    )
    selectionEntryObserver = new IntersectionObserver(
      ([entry]) => {
        showFloatingSelectionButton.value = Boolean(entry && !entry.isIntersecting)
      },
      { threshold: 0 },
    )
    syncSelectionEntryObserver()
  }

  loadCatalog()
  loadCategories()
})

onBeforeUnmount(() => {
  catalogRequestGuard.cancel()
  window.clearTimeout(searchTimer)
  window.clearTimeout(feedbackTimer)
  loadMoreObserver?.disconnect()
  selectionEntryObserver?.disconnect()
})
</script>

<template>
  <section
    class="mx-auto max-w-[1500px]"
    :class="selectionMode ? 'pb-[22rem] sm:pb-52 lg:pb-28' : ''"
    :aria-busy="loading"
  >
    <header class="flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
      <div>
        <h1 class="font-serif text-4xl text-purple md:text-5xl">Seu catálogo de bordados</h1>
        <p class="mt-2 text-muted">Encontre rapidamente a matriz que você precisa.</p>
      </div>
      <div class="flex flex-wrap gap-3 self-start">
        <button
          v-if="!selectionMode"
          ref="selectionEntryButton"
          class="inline-flex items-center justify-center gap-2 rounded-xl border border-line bg-white px-5 py-3 font-semibold text-purple shadow-sm transition hover:bg-cream"
          @click="startSelection"
        >
          <ListChecks :size="19" />
          Selecionar matrizes
        </button>
        <button v-else class="rounded-xl border border-line bg-white px-5 py-3 font-semibold text-purple" @click="cancelSelection">
          Cancelar seleção
        </button>
        <button class="primary-button" @click="router.push('/importar')">
          <Upload :size="19" />
          Importar matrizes
        </button>
      </div>
    </header>

    <div class="mt-9 flex flex-col items-stretch gap-3 lg:flex-row lg:items-center">
      <label class="relative flex-1">
        <span class="sr-only">Pesquisar desenhos por nome ou categoria</span>
        <Search class="absolute left-4 top-1/2 -translate-y-1/2 text-muted" :size="21" />
        <input
          v-model="query"
          type="search"
          class="field py-4 pl-12 pr-12 text-base"
          placeholder="Busque por nome ou categoria"
          autocomplete="off"
        />
        <button
          v-if="query"
          type="button"
          class="absolute right-3 top-1/2 -translate-y-1/2 rounded-full p-2 text-muted hover:bg-cream hover:text-purple"
          aria-label="Limpar pesquisa"
          @click="clearSearch"
        >
          <X :size="18" />
        </button>
      </label>

      <p class="whitespace-nowrap text-sm text-muted" aria-live="polite">
        <strong class="text-purple">{{ visibleTotal }}</strong>
        {{ resultLabel }}
      </p>
    </div>

    <div class="mt-5 flex flex-wrap gap-2" aria-label="Filtros do catálogo">
      <button
        :class="[
          'rounded-full px-4 py-2 text-sm font-medium transition',
          selectedCategory === null && !uncategorizedOnly && !favoritesOnly
            ? 'bg-terracotta text-white'
            : 'border border-line bg-white text-muted',
        ]"
        @click="selectAll"
      >
        Todos
      </button>
      <button
        :class="[
          'rounded-full px-4 py-2 text-sm font-medium transition',
          uncategorizedOnly
            ? 'bg-terracotta text-white'
            : 'border border-line bg-white text-muted',
        ]"
        :aria-pressed="uncategorizedOnly"
        @click="selectUncategorized"
      >
        Sem categoria
      </button>
      <button
        v-for="category in categories"
        :key="category.id"
        :class="[
          'rounded-full px-4 py-2 text-sm font-medium transition',
          selectedCategory === category.id
            ? 'bg-terracotta text-white'
            : 'border border-line bg-white text-muted',
        ]"
        @click="selectCategory(category.id)"
      >
        {{ category.nome }}
      </button>
      <button
        :class="[
          'flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition',
          favoritesOnly ? 'bg-gold text-white' : 'border border-line bg-white text-muted',
        ]"
        :aria-pressed="favoritesOnly"
        @click="toggleFavoritesFilter"
      >
        <Star :size="16" :class="favoritesOnly ? 'fill-white' : ''" />
        Favoritos
      </button>
    </div>

    <div v-if="loading" class="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <div
        v-for="placeholder in catalogPageSize"
        :key="placeholder"
        class="overflow-hidden rounded-[18px] border border-line bg-white"
      >
        <div class="aspect-square animate-pulse bg-line/60"></div>
        <div class="space-y-3 p-4">
          <div class="h-4 w-2/3 animate-pulse rounded bg-line"></div>
          <div class="h-6 w-1/3 animate-pulse rounded-full bg-line"></div>
        </div>
      </div>
    </div>

    <div v-else-if="error" class="mt-12 rounded-2xl border border-line bg-white p-10 text-center">
      <p class="text-muted">{{ error }}</p>
      <button class="primary-button mt-5" @click="loadCatalog">
        <RefreshCw :size="18" />
        Tentar novamente
      </button>
    </div>

    <div
      v-else-if="!visibleItems.length"
      class="mt-12 rounded-2xl border border-line bg-white p-12 text-center"
    >
      <FolderOpen class="mx-auto text-sage" :size="42" />
      <h2 class="mt-4 font-serif text-2xl text-purple">
        {{
          showAllCategorizedMessage
            ? 'Todas as matrizes já foram categorizadas'
            : hasActiveFilters
              ? 'Nenhum desenho encontrado'
              : 'Seu catálogo está esperando o primeiro bordado'
        }}
      </h2>
      <p class="mt-2 text-sm text-muted">
        {{
          showAllCategorizedMessage
            ? 'Não há matrizes pendentes de organização.'
            : hasActiveFilters
              ? 'Tente ajustar sua busca ou os filtros.'
              : 'Importe uma matriz .PES para começar.'
        }}
      </p>
    </div>

    <div v-else class="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <DesignCard
        v-for="design in visibleItems"
        :key="design.id"
        :design="design"
        :favorite-loading="favoritePendingIds.has(design.id)"
        :selection-mode="selectionMode"
        :selected="selected.has(design.id)"
        @open="openDetail"
        @favorite="toggleFavorite"
        @select="toggleSelection"
      />
    </div>

    <div v-if="!loading && visibleItems.length" class="mt-8 flex flex-col items-center gap-3">
      <div
        v-if="hasMore"
        ref="loadMoreSentinel"
        class="h-px w-full"
        aria-hidden="true"
      ></div>
      <p v-if="loadMoreError" class="text-sm text-red-700" role="alert">{{ loadMoreError }}</p>
      <button
        v-if="hasMore"
        type="button"
        class="primary-button min-w-56"
        :disabled="loadingMore"
        @click="loadMore"
      >
        <LoadingSpinner v-if="loadingMore" />
        <RefreshCw v-else :size="18" />
        {{ loadingMore ? 'Carregando desenhos…' : 'Carregar mais desenhos' }}
      </button>
      <p v-else class="text-sm text-muted">Todos os desenhos foram carregados.</p>
    </div>
  </section>

  <div
    v-if="detailLoading"
    class="fixed inset-0 z-[60] flex items-center justify-center bg-ink/60 text-white"
  >
    <LoadingSpinner />
  </div>
  <DesignModal
    v-if="detail && !editingDetail && !confirmingRemoval && !confirmingUngroup"
    :design="detail"
    :favorite-loading="favoritePendingIds.has(detail.id)"
    @close="closeDetail"
    @edit="editingDetail = true"
    @favorite="toggleFavorite"
    @remove="confirmingRemoval = true"
    @ungroup="confirmingUngroup = true"
  />
  <DesignEditModal
    v-if="detail && editingDetail"
    :design="detail"
    :categories="categories"
    @close="editingDetail = false"
    @saved="handleEditSaved"
  />
  <RemovalConfirmModal
    v-if="detail && confirmingRemoval"
    :design-name="detail.nome"
    :loading="removalLoading"
    :error="removalError"
    @cancel="confirmingRemoval = false"
    @confirm="moveDetailToTrash"
  />
  <UngroupConfirmModal
    v-if="detail && confirmingUngroup"
    :design-name="detail.nome"
    :variation-count="detail.matrizes.length"
    :loading="ungroupLoading"
    :error="ungroupError"
    @cancel="confirmingUngroup = false; ungroupError = ''"
    @confirm="ungroupDetail"
  />

  <div
    v-if="favoriteFeedback"
    class="fixed right-5 z-[80] max-w-sm rounded-xl bg-purple px-4 py-3 text-sm font-medium text-white shadow-soft"
    :class="showFloatingSelectionButton && !selectionMode ? 'bottom-24' : 'bottom-5'"
    role="status"
    aria-live="polite"
  >
    {{ favoriteFeedback }}
  </div>

  <button
    v-if="!selectionMode && showFloatingSelectionButton && visibleItems.length"
    type="button"
    class="fixed bottom-5 right-5 z-40 inline-flex items-center justify-center gap-2 rounded-full bg-purple px-5 py-3 font-semibold text-white shadow-2xl transition hover:-translate-y-0.5 hover:bg-purple/90 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-purple/25"
    aria-label="Iniciar seleção de matrizes"
    @click="startSelection"
  >
    <ListChecks :size="20" />
    Selecionar matrizes
  </button>

  <div
    v-if="selectionMode"
    class="fixed bottom-4 left-4 right-4 z-50 flex max-h-[calc(100vh-2rem)] flex-col gap-3 overflow-y-auto rounded-2xl border border-line bg-white p-4 shadow-2xl md:left-[16rem] md:right-6 lg:flex-row lg:items-center lg:overflow-visible lg:px-6"
  >
    <div class="shrink-0" aria-live="polite">
      <strong class="text-purple">{{ selectedDesigns.length }}</strong>
      <span class="ml-1 text-sm text-muted">{{ selectedDesigns.length === 1 ? 'matriz selecionada' : 'matrizes selecionadas' }}</span>
    </div>
    <div class="flex min-w-0 flex-1 flex-col gap-2 sm:flex-row">
      <label class="min-w-0 flex-1">
        <span class="sr-only">Categoria para as matrizes selecionadas</span>
        <select
          v-model="bulkCategoryId"
          class="field !py-2.5"
          :disabled="!selectedDesigns.length"
        >
          <option value="">Escolha uma categoria</option>
          <option v-for="category in categories" :key="category.id" :value="String(category.id)">
            {{ category.nome }}
          </option>
        </select>
      </label>
      <button
        type="button"
        class="primary-button whitespace-nowrap !px-4 !py-2.5"
        :disabled="!selectedDesigns.length || !bulkSelectedCategory"
        @click="openBulkCategoryConfirmation"
      >
        <FolderInput :size="18" />
        Aplicar categoria
      </button>
    </div>
    <div class="flex flex-col gap-2 sm:flex-row">
      <button
        type="button"
        class="inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl border border-purple px-4 py-2.5 font-semibold text-purple transition hover:bg-purple hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
        :disabled="!canGroupSelection"
        :title="selectedDesigns.some((design) => design.agrupado)
          ? 'Desenhos já agrupados não podem entrar em um novo agrupamento.'
          : selectedDesigns.length < 2
            ? 'Selecione pelo menos duas matrizes.'
            : undefined"
        @click="openGroupConfirmation"
      >
        <Combine :size="18" />
        Agrupar
      </button>
      <button
        type="button"
        class="inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl border border-line px-4 py-2.5 font-semibold text-purple"
        :disabled="!selectedDesigns.length"
        @click="openCreateShowcase"
      >
        <GalleryHorizontalEnd :size="18" />
        Criar vitrine
      </button>
      <button
        type="button"
        class="rounded-xl border border-line px-4 py-2.5 font-semibold text-muted"
        @click="cancelSelection"
      >
        Cancelar
      </button>
    </div>
  </div>

  <BulkCategoryModal
    v-if="bulkCategoryModalOpen && bulkSelectedCategory"
    :category-name="bulkSelectedCategory.nome"
    :count="bulkCategoryRequestedCount"
    :loading="bulkCategoryLoading"
    :error="bulkCategoryError"
    :updated-count="bulkCategoryUpdatedCount"
    :failures="bulkCategoryFailures"
    @cancel="closeBulkCategoryModal"
    @confirm="applyBulkCategory"
  />
  <GroupDesignsModal
    v-if="groupModalOpen"
    :designs="groupCandidates"
    :preparing="groupPreparing"
    :loading="groupLoading"
    :error="groupError"
    @cancel="closeGroupModal"
    @confirm="applyGrouping"
  />
  <ShowcaseCreateModal
    v-if="createModalOpen"
    :designs="selectedDesigns"
    :loading="creatingShowcase"
    :error="createError"
    @close="createModalOpen = false"
    @remove="removeSelection"
    @create="createShowcase"
  />
  <ShowcaseCreatedModal
    v-if="createdShowcase"
    :showcase="createdShowcase"
    :feedback="shareFeedback"
    @close="createdShowcase = null; shareFeedback = ''"
    @copy="copyCreatedLink"
    @whatsapp="shareCreatedOnWhatsApp"
  />
</template>

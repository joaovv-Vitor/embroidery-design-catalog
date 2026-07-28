<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { AlertCircle, Edit3, Hash, Plus, Save, Tag as TagIcon, Trash2, X } from 'lucide-vue-next'

import type { Tag } from '@catalogo-bordados/shared'
import { apiErrorMessage } from '@catalogo-bordados/shared'
import { catalogService } from '@catalogo-runtime/services/catalogService'
import { catalogStore } from '@catalogo-runtime/services/catalogStore'

import LoadingSpinner from '../components/ui/LoadingSpinner.vue'

const tags = ref<Tag[]>([])
const loading = ref(true)
const saving = ref(false)
const deletingId = ref<number | null>(null)
const error = ref('')
const success = ref('')
const formOpen = ref(false)
const editingId = ref<number | null>(null)
const name = ref('')

async function loadTags(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    tags.value = await catalogStore.getTags()
  } catch (requestError) {
    error.value = apiErrorMessage(requestError, 'Não foi possível carregar as tags.')
  } finally {
    loading.value = false
  }
}

function openCreateForm(): void {
  editingId.value = null
  name.value = ''
  error.value = ''
  success.value = ''
  formOpen.value = true
}

function openEditForm(tag: Tag): void {
  editingId.value = tag.id
  name.value = tag.nome
  error.value = ''
  success.value = ''
  formOpen.value = true
}

function closeForm(): void {
  if (saving.value) return
  formOpen.value = false
  editingId.value = null
  error.value = ''
}

async function saveTag(): Promise<void> {
  const normalizedName = name.value.trim().replace(/\s+/g, ' ')
  if (!normalizedName) {
    error.value = 'Informe o nome da tag.'
    return
  }

  saving.value = true
  error.value = ''
  success.value = ''

  try {
    if (editingId.value === null) {
      const createdTag = await catalogService.createTag({ nome: normalizedName })
      catalogStore.upsertTag(createdTag)
      tags.value = [...tags.value, createdTag]
        .sort((left, right) => left.nome.localeCompare(right.nome, 'pt-BR'))
      success.value = 'Tag criada com sucesso.'
    } else {
      const updatedTag = await catalogService.updateTag(editingId.value, { nome: normalizedName })
      catalogStore.upsertTag(updatedTag)
      tags.value = tags.value
        .map((tag) => tag.id === updatedTag.id ? updatedTag : tag)
        .sort((left, right) => left.nome.localeCompare(right.nome, 'pt-BR'))
      success.value = 'Tag atualizada com sucesso.'
    }

    formOpen.value = false
    editingId.value = null
  } catch (requestError) {
    error.value = apiErrorMessage(requestError, 'Não foi possível salvar a tag.')
  } finally {
    saving.value = false
  }
}

async function deleteTag(tag: Tag): Promise<void> {
  const confirmed = window.confirm(
    `Excluir a tag “${tag.nome}”? Esta ação não poderá ser desfeita.`,
  )
  if (!confirmed) return

  deletingId.value = tag.id
  error.value = ''
  success.value = ''

  try {
    await catalogService.deleteTag(tag.id)
    catalogStore.removeTag(tag.id)
    tags.value = tags.value.filter((item) => item.id !== tag.id)
    success.value = 'Tag excluída com sucesso.'
  } catch (requestError) {
    error.value = apiErrorMessage(
      requestError,
      'Não foi possível excluir a tag. Remova os vínculos com os desenhos e tente novamente.',
    )
  } finally {
    deletingId.value = null
  }
}

onMounted(loadTags)
</script>

<template>
  <section class="mx-auto max-w-5xl">
    <header class="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
      <div>
        <h1 class="font-serif text-4xl text-purple md:text-5xl">Tags</h1>
        <p class="mt-2 text-muted">
          Crie termos flexíveis para descrever e encontrar seus desenhos.
        </p>
      </div>
      <button class="primary-button self-start" @click="openCreateForm">
        <Plus :size="19" />
        Nova tag
      </button>
    </header>

    <div
      v-if="error && !formOpen"
      class="mt-6 flex items-start gap-2 rounded-xl bg-red-50 p-4 text-sm text-red-700"
      role="alert"
    >
      <AlertCircle :size="19" class="shrink-0" />
      <span>{{ error }}</span>
    </div>
    <div v-if="success" class="mt-6 rounded-xl bg-green-50 p-4 text-sm text-green-700" role="status">
      {{ success }}
    </div>

    <div v-if="loading" class="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <div v-for="item in 6" :key="item" class="h-28 animate-pulse rounded-2xl bg-line/60"></div>
    </div>

    <div v-else-if="!tags.length" class="mt-9 rounded-3xl border border-line bg-white p-12 text-center">
      <TagIcon class="mx-auto text-sage" :size="46" />
      <h2 class="mt-4 font-serif text-2xl text-purple">Nenhuma tag cadastrada</h2>
      <p class="mt-2 text-sm text-muted">
        Crie a primeira tag para complementar a organização por categorias.
      </p>
      <button class="primary-button mt-6" @click="openCreateForm">
        <Plus :size="18" />
        Criar tag
      </button>
    </div>

    <div v-else class="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <article
        v-for="tag in tags"
        :key="tag.id"
        class="rounded-2xl border border-line bg-white p-5 shadow-sm transition hover:shadow-soft"
      >
        <div class="flex min-w-0 items-center gap-3">
          <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-sage/10 text-sage">
            <Hash :size="21" />
          </span>
          <div class="min-w-0">
            <h2 class="truncate font-semibold text-purple">{{ tag.nome }}</h2>
            <p class="mt-1 text-xs text-muted">Tag de organização</p>
          </div>
        </div>

        <div class="mt-5 flex gap-2 border-t border-line pt-4">
          <button
            type="button"
            class="inline-flex flex-1 items-center justify-center gap-2 rounded-xl border border-line px-3 py-2 text-sm font-medium text-purple transition hover:bg-cream"
            @click="openEditForm(tag)"
          >
            <Edit3 :size="16" />
            Editar
          </button>
          <button
            type="button"
            class="inline-flex items-center justify-center rounded-xl border border-line px-3 py-2 text-muted transition hover:border-red-200 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
            :aria-label="`Excluir tag ${tag.nome}`"
            :disabled="deletingId !== null"
            @click="deleteTag(tag)"
          >
            <LoadingSpinner v-if="deletingId === tag.id" />
            <Trash2 v-else :size="17" />
          </button>
        </div>
      </article>
    </div>

    <div class="mt-8 flex items-start gap-3 rounded-2xl border border-line bg-cream p-4 text-sm text-muted">
      <AlertCircle :size="19" class="shrink-0 text-terracotta" />
      <p>
        Tags vinculadas a desenhos não podem ser excluídas. Remova os vínculos nos desenhos antes de
        tentar novamente.
      </p>
    </div>

    <div
      v-if="formOpen"
      class="fixed inset-0 z-[70] flex items-center justify-center bg-ink/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tag-form-title"
      @click.self="closeForm"
    >
      <form class="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl sm:p-8" @submit.prevent="saveTag">
        <div class="flex items-start justify-between gap-4">
          <div>
            <h2 id="tag-form-title" class="font-serif text-3xl text-purple">
              {{ editingId === null ? 'Nova tag' : 'Editar tag' }}
            </h2>
            <p class="mt-1 text-sm text-muted">
              Use um termo curto que ajude na pesquisa dos desenhos.
            </p>
          </div>
          <button
            type="button"
            class="rounded-full border border-line p-2 text-muted"
            aria-label="Fechar formulário"
            :disabled="saving"
            @click="closeForm"
          >
            <X />
          </button>
        </div>

        <div
          v-if="error"
          class="mt-5 flex items-start gap-2 rounded-xl bg-red-50 p-4 text-sm text-red-700"
          role="alert"
        >
          <AlertCircle :size="18" class="shrink-0" />
          <span>{{ error }}</span>
        </div>

        <label class="mt-7 block text-sm font-medium text-purple">
          Nome
          <input
            v-model="name"
            class="field mt-2"
            maxlength="120"
            placeholder="Ex.: Infantil, Páscoa ou Aplique"
            required
            autofocus
            :disabled="saving"
          />
        </label>

        <div class="mt-7 flex justify-end gap-3">
          <button
            type="button"
            class="rounded-xl border border-line px-5 py-3 font-semibold text-purple"
            :disabled="saving"
            @click="closeForm"
          >
            Cancelar
          </button>
          <button class="primary-button" :disabled="saving">
            <LoadingSpinner v-if="saving" />
            <Save v-else :size="18" />
            {{ saving ? 'Salvando…' : 'Salvar tag' }}
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { CheckCircle2, FolderInput, X } from 'lucide-vue-next'

import LoadingSpinner from '../ui/LoadingSpinner.vue'

defineProps<{
  categoryName: string
  count: number
  loading?: boolean
  error?: string
  updatedCount?: number | null
  failures?: Array<{
    desenho_id: number
    nome: string
    motivo: string
  }>
}>()

defineEmits<{
  cancel: []
  confirm: []
}>()
</script>

<template>
  <div
    class="fixed inset-0 z-[80] flex items-center justify-center bg-ink/70 p-4 backdrop-blur-sm"
    role="alertdialog"
    aria-modal="true"
    aria-labelledby="bulk-category-title"
    @click.self="!loading && $emit('cancel')"
  >
    <div class="w-full max-w-xl rounded-3xl bg-white p-6 shadow-2xl sm:p-8">
      <div class="flex items-start justify-between gap-4">
        <span class="rounded-2xl bg-[#EDF3ED] p-3 text-sage">
          <CheckCircle2 v-if="updatedCount !== null && updatedCount !== undefined" :size="28" />
          <FolderInput v-else :size="28" />
        </span>
        <button
          type="button"
          class="rounded-full border border-line p-2 text-muted"
          :aria-label="updatedCount !== null && updatedCount !== undefined ? 'Fechar resultado' : 'Cancelar alteração'"
          :disabled="loading"
          @click="$emit('cancel')"
        >
          <X />
        </button>
      </div>

      <template v-if="updatedCount === null || updatedCount === undefined">
        <h2 id="bulk-category-title" class="mt-5 font-serif text-3xl text-purple">
          Aplicar categoria?
        </h2>
        <p class="mt-3 text-sm leading-6 text-muted">
          Aplicar a categoria
          <strong class="text-ink">{{ categoryName }}</strong>
          a
          <strong class="text-ink">{{ count }}</strong>
          {{ count === 1 ? 'matriz' : 'matrizes' }}?
        </p>
      </template>

      <template v-else>
        <h2 id="bulk-category-title" class="mt-5 font-serif text-3xl text-purple">
          Classificação concluída
        </h2>
        <p class="mt-3 text-sm leading-6 text-muted">
          <strong class="text-ink">{{ updatedCount }}</strong>
          {{ updatedCount === 1 ? 'matriz foi atualizada' : 'matrizes foram atualizadas' }}
          com a categoria <strong class="text-ink">{{ categoryName }}</strong>.
        </p>

        <div v-if="failures?.length" class="mt-5 rounded-2xl bg-amber-50 p-4">
          <p class="text-sm font-semibold text-amber-900">
            {{ failures.length }} {{ failures.length === 1 ? 'matriz não foi atualizada' : 'matrizes não foram atualizadas' }}:
          </p>
          <ul class="mt-3 space-y-2 text-sm text-amber-900">
            <li v-for="failure in failures" :key="failure.desenho_id">
              <strong>{{ failure.nome }}</strong>: {{ failure.motivo }}
            </li>
          </ul>
        </div>
      </template>

      <p v-if="error" class="mt-4 rounded-xl bg-red-50 p-3 text-sm text-red-700" role="alert">
        {{ error }}
      </p>

      <div class="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button
          type="button"
          class="rounded-xl border border-line px-5 py-3 font-semibold text-purple"
          :disabled="loading"
          @click="$emit('cancel')"
        >
          {{ updatedCount !== null && updatedCount !== undefined ? 'Fechar' : 'Cancelar' }}
        </button>
        <button
          v-if="updatedCount === null || updatedCount === undefined"
          type="button"
          class="primary-button"
          :disabled="loading"
          @click="$emit('confirm')"
        >
          <LoadingSpinner v-if="loading" />
          <FolderInput v-else :size="18" />
          {{ loading ? 'Aplicando…' : 'Aplicar categoria' }}
        </button>
      </div>
    </div>
  </div>
</template>

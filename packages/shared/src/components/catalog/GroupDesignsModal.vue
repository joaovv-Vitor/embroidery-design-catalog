<script setup lang="ts">
import { computed, ref } from 'vue'
import { AlertCircle, Combine, ImageOff, X } from 'lucide-vue-next'

import type { DesenhoDetalhe } from '@catalogo-bordados/shared'

import ApiImage from '../ui/ApiImage.vue'
import LoadingSpinner from '../ui/LoadingSpinner.vue'

const props = defineProps<{
  designs: DesenhoDetalhe[]
  preparing?: boolean
  loading?: boolean
  error?: string
}>()

const emit = defineEmits<{
  cancel: []
  confirm: [name: string]
}>()

const name = ref('')
const validationError = ref('')
const pointsFormatter = new Intl.NumberFormat('pt-BR')
const numberFormatter = new Intl.NumberFormat('pt-BR', {
  maximumFractionDigits: 1,
})

const variations = computed(() =>
  props.designs.flatMap((design) =>
    design.matrizes.map((matrix) => ({
      design,
      matrix,
    })),
  ),
)

function formatDimensions(widthMm: number, heightMm: number): string {
  return `${numberFormatter.format(widthMm / 10)} × ${numberFormatter.format(heightMm / 10)} cm`
}

function submit(): void {
  const normalizedName = name.value.trim()
  if (!normalizedName) {
    validationError.value = 'Informe o nome do desenho agrupado.'
    return
  }
  validationError.value = ''
  emit('confirm', normalizedName)
}
</script>

<template>
  <div
    class="fixed inset-0 z-[80] flex items-center justify-center bg-ink/70 p-3 backdrop-blur-sm sm:p-5"
    role="dialog"
    aria-modal="true"
    aria-labelledby="group-designs-title"
    @click.self="!loading && !preparing && emit('cancel')"
  >
    <div class="max-h-[94vh] w-full max-w-4xl overflow-y-auto rounded-3xl bg-white p-5 shadow-2xl sm:p-8">
      <div class="flex items-start justify-between gap-4">
        <span class="rounded-2xl bg-purple/10 p-3 text-purple">
          <Combine :size="28" />
        </span>
        <button
          type="button"
          class="rounded-full border border-line p-2 text-muted"
          aria-label="Cancelar agrupamento"
          :disabled="loading || preparing"
          @click="emit('cancel')"
        >
          <X />
        </button>
      </div>

      <h2 id="group-designs-title" class="mt-5 font-serif text-3xl text-purple">
        Agrupar como o mesmo desenho
      </h2>
      <p class="mt-2 text-sm leading-6 text-muted">
        Confira as matrizes. Os arquivos originais, categorias e localizações não serão alterados.
      </p>

      <div v-if="preparing" class="mt-8 flex items-center justify-center gap-3 rounded-2xl bg-cream p-10 text-muted">
        <LoadingSpinner />
        Carregando informações das matrizes…
      </div>

      <div v-else class="mt-7 grid gap-4 sm:grid-cols-2">
        <article
          v-for="{ design, matrix } in variations"
          :key="matrix.id"
          class="grid grid-cols-[88px_minmax(0,1fr)] gap-4 rounded-2xl border border-line p-3"
        >
          <div class="flex aspect-square items-center justify-center overflow-hidden rounded-xl bg-cream p-2">
            <ApiImage
              v-if="design.preview_url"
              :path="design.preview_url"
              :alt="`Preview de ${matrix.nome_arquivo}`"
              class="h-full w-full object-contain"
            />
            <ImageOff v-else :size="28" class="text-muted" />
          </div>

          <div class="min-w-0">
            <h3 class="truncate text-sm font-semibold text-ink" :title="matrix.nome_arquivo">
              {{ matrix.nome_arquivo }}
            </h3>
            <p class="mt-1 text-sm font-medium text-purple">
              {{ formatDimensions(matrix.largura_mm, matrix.altura_mm) }}
            </p>
            <dl class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
              <div>
                <dt class="inline">Pontos:</dt>
                <dd class="ml-1 inline font-medium text-ink">
                  {{ pointsFormatter.format(matrix.quantidade_pontos) }}
                </dd>
              </div>
              <div>
                <dt class="inline">Cores:</dt>
                <dd class="ml-1 inline font-medium text-ink">{{ matrix.quantidade_cores }}</dd>
              </div>
            </dl>
          </div>
        </article>
      </div>

      <label class="mt-7 block">
        <span class="mb-2 block text-sm font-semibold text-purple">Nome do desenho agrupado</span>
        <input
          v-model="name"
          class="field"
          type="text"
          maxlength="255"
          autocomplete="off"
          placeholder="Ex.: Ursinha floral"
          :disabled="loading || preparing"
          @input="validationError = ''"
          @keydown.enter.prevent="submit"
        />
      </label>

      <p
        v-if="validationError || error"
        class="mt-4 flex gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700"
        role="alert"
      >
        <AlertCircle :size="18" class="shrink-0" />
        {{ validationError || error }}
      </p>

      <div class="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button
          type="button"
          class="rounded-xl border border-line px-5 py-3 font-semibold text-purple"
          :disabled="loading || preparing"
          @click="emit('cancel')"
        >
          Cancelar
        </button>
        <button
          type="button"
          class="primary-button"
          :disabled="loading || preparing || variations.length < 2"
          @click="submit"
        >
          <LoadingSpinner v-if="loading" />
          <Combine v-else :size="18" />
          {{ loading ? 'Agrupando…' : `Agrupar ${variations.length} matrizes` }}
        </button>
      </div>
    </div>
  </div>
</template>

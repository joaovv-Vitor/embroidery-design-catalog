<script setup lang="ts">
import { AlertCircle, Unlink2, X } from 'lucide-vue-next'

import LoadingSpinner from '../ui/LoadingSpinner.vue'

defineProps<{
  designName: string
  variationCount: number
  loading?: boolean
  error?: string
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
    aria-labelledby="ungroup-title"
    @click.self="!loading && $emit('cancel')"
  >
    <div class="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl sm:p-8">
      <div class="flex items-start justify-between gap-4">
        <span class="rounded-2xl bg-amber-50 p-3 text-amber-800">
          <Unlink2 :size="28" />
        </span>
        <button
          type="button"
          class="rounded-full border border-line p-2 text-muted"
          aria-label="Cancelar"
          :disabled="loading"
          @click="$emit('cancel')"
        >
          <X />
        </button>
      </div>

      <h2 id="ungroup-title" class="mt-5 font-serif text-3xl text-purple">
        Desfazer agrupamento?
      </h2>
      <p class="mt-3 text-sm leading-6 text-muted">
        O desenho <strong class="text-ink">{{ designName }}</strong> será separado em
        <strong class="text-ink">{{ variationCount }}</strong>
        {{ variationCount === 1 ? 'card' : 'cards' }} novamente.
        Nenhum arquivo será apagado ou alterado.
      </p>

      <p
        v-if="error"
        class="mt-4 flex gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700"
        role="alert"
      >
        <AlertCircle :size="18" class="shrink-0" />
        {{ error }}
      </p>

      <div class="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button
          type="button"
          class="rounded-xl border border-line px-5 py-3 font-semibold text-purple"
          :disabled="loading"
          @click="$emit('cancel')"
        >
          Cancelar
        </button>
        <button
          type="button"
          class="inline-flex items-center justify-center gap-2 rounded-xl bg-amber-700 px-5 py-3 font-semibold text-white disabled:opacity-60"
          :disabled="loading"
          @click="$emit('confirm')"
        >
          <LoadingSpinner v-if="loading" />
          <Unlink2 v-else :size="18" />
          {{ loading ? 'Desagrupando…' : 'Desfazer agrupamento' }}
        </button>
      </div>
    </div>
  </div>
</template>

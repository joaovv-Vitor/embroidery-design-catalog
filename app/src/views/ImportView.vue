<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  AlertCircle,
  CheckCircle2,
  FileCheck2,
  FileX2,
  FolderOpen,
  RotateCcw,
  Trash2,
  UploadCloud,
} from 'lucide-vue-next'

import {
  activeImportBatchId,
  apiErrorMessage,
  forgetActiveImportBatch,
  isImportBatchTerminal,
  pollImportBatch,
  rememberActiveImportBatch,
  uploadReliableBatch,
  type ImportacaoLote,
  type PesImportCandidate,
} from '@catalogo-bordados/shared'
import LoadingSpinner from '@catalogo-bordados/shared/components/ui/LoadingSpinner.vue'

import { importSelectionAdapter } from '@/platform/importSelection'
import { catalogStore } from '@/services/catalogStore'
import { importService } from '@/services/importService'

const router = useRouter()
const selectedFiles = ref<PesImportCandidate[]>([])
const origin = ref('')
const batchName = ref('')
const dragging = ref(false)
const sending = ref(false)
const uploadProgress = ref(0)
const report = ref<ImportacaoLote | null>(null)
const error = ref('')
const ignoredFiles = ref(0)
const desktop = importSelectionAdapter.supportsNativeDirectory
const scanningFolder = ref(false)
const preparingFiles = ref(false)
const selectedFolderName = ref('')
const unreadableEntries = ref(0)
const emptySelectedFolder = ref(false)
const restoredBatch = ref(false)
let trackingController: AbortController | null = null

const totalSize = computed(() =>
  selectedFiles.value.reduce((total, selected) => total + selected.size, 0),
)

const hasRelativePaths = computed(() =>
  selectedFiles.value.some((selected) => selected.relativePath !== selected.name),
)
const batchFinished = computed(() => report.value ? isImportBatchTerminal(report.value) : false)
const batchProgress = computed(() => {
  if (!report.value?.total_arquivos) return 0
  return Math.round((report.value.arquivos_processados / report.value.total_arquivos) * 100)
})
const pendingFiles = computed(() =>
  report.value?.itens.filter((item) => item.status === 'aguardando').length ?? 0,
)
const reportTitle = computed(() => {
  if (!report.value || !batchFinished.value) return 'Importação em andamento'
  return report.value.status === 'concluido'
    ? 'Importação concluída'
    : 'Importação concluída com ocorrências'
})

function itemStatusLabel(status: string): string {
  return {
    aguardando: 'Aguardando',
    processando: 'Processando',
    importado: 'Importado',
    duplicado: 'Duplicado',
    invalido: 'Inválido',
    erro: 'Erro',
  }[status] ?? status
}

function itemStatusClass(status: string): string {
  if (status === 'importado') return 'bg-green-50 text-green-700'
  if (status === 'duplicado') return 'bg-amber-50 text-amber-800'
  if (status === 'aguardando' || status === 'processando') return 'bg-blue-50 text-blue-700'
  return 'bg-red-50 text-red-700'
}

function addFiles(fileList: FileList | File[]): void {
  error.value = ''
  report.value = null

  const files = Array.from(fileList)
  const candidates = importSelectionAdapter.fromBrowserFiles(files)
  ignoredFiles.value += files.length - candidates.length
  const existingKeys = new Set(selectedFiles.value.map(({ key }) => key))
  for (const candidate of candidates) {
    if (existingKeys.has(candidate.key)) continue
    existingKeys.add(candidate.key)
    selectedFiles.value.push(candidate)
  }

  if (!candidates.length && files.length) {
    error.value = 'Nenhum arquivo .PES foi encontrado na seleção.'
  }
}

async function selectDesktopFolder(): Promise<void> {
  scanningFolder.value = true
  error.value = ''
  report.value = null
  emptySelectedFolder.value = false

  try {
    const selection = await importSelectionAdapter.selectDirectory()
    if (!selection) return

    selectedFolderName.value = selection.folderName
    unreadableEntries.value = selection.unreadableEntries
    emptySelectedFolder.value = selection.files.length === 0
    selectedFiles.value = selection.files
  } catch (selectionError) {
    error.value = apiErrorMessage(selectionError, 'Não foi possível ler a pasta selecionada.')
  } finally {
    scanningFolder.value = false
  }
}

async function clearSelection(): Promise<void> {
  selectedFiles.value = []
  selectedFolderName.value = ''
  unreadableEntries.value = 0
  emptySelectedFolder.value = false
  if (desktop) {
    try {
      await importSelectionAdapter.clearDirectory()
    } catch {
      // A seleção visual já foi cancelada; o estado nativo será substituído depois.
    }
  }
}

function handleInput(event: Event): void {
  const input = event.target as HTMLInputElement
  if (input.files) addFiles(input.files)
  input.value = ''
}

function handleDrop(event: DragEvent): void {
  dragging.value = false
  if (event.dataTransfer?.files) addFiles(event.dataTransfer.files)
}

function removeFile(index: number): void {
  selectedFiles.value.splice(index, 1)
}

function formatSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

async function submit(): Promise<void> {
  if (!selectedFiles.value.length) return

  sending.value = true
  error.value = ''
  uploadProgress.value = 0

  try {
    report.value = await uploadReliableBatch(
      importService,
      selectedFiles.value,
      {
        identificacao_origem: origin.value.trim() || undefined,
        nome_lote: batchName.value.trim() || undefined,
      },
      {
        onBatch: (batch) => {
          report.value = batch
          rememberActiveImportBatch(window.localStorage, batch.id)
        },
      },
    )
    finishTrackingIfComplete()
  } catch (requestError) {
    error.value = report.value
      ? 'A conexão foi interrompida, mas o lote continua registrado. O acompanhamento será retomado.'
      : apiErrorMessage(requestError, 'Não foi possível iniciar este lote.')
    if (report.value) void resumeTracking(report.value.id)
  } finally {
    preparingFiles.value = false
    if (!report.value || isImportBatchTerminal(report.value)) sending.value = false
  }
}

function finishTrackingIfComplete(): void {
  if (!report.value || !isImportBatchTerminal(report.value)) return
  forgetActiveImportBatch(window.localStorage)
  catalogStore.invalidateCatalog()
  sending.value = false
}

async function resumeTracking(batchId: number): Promise<void> {
  trackingController?.abort()
  trackingController = new AbortController()
  sending.value = true
  try {
    report.value = await pollImportBatch(
      importService,
      batchId,
      (batch) => {
        report.value = batch
      },
      trackingController.signal,
    )
    finishTrackingIfComplete()
  } catch (requestError) {
    error.value = apiErrorMessage(
      requestError,
      'Não foi possível atualizar o lote agora. Recarregue a página para tentar novamente.',
    )
    sending.value = false
  }
}

async function finalizePendingFiles(): Promise<void> {
  if (!report.value || !pendingFiles.value) return
  error.value = ''
  try {
    report.value = await importService.finalizePendingBatchItems(report.value.id)
    if (isImportBatchTerminal(report.value)) finishTrackingIfComplete()
    else void resumeTracking(report.value.id)
  } catch (requestError) {
    error.value = apiErrorMessage(
      requestError,
      'Não foi possível encerrar os arquivos que não chegaram ao servidor.',
    )
  }
}

function reset(): void {
  void clearSelection()
  origin.value = ''
  batchName.value = ''
  uploadProgress.value = 0
  report.value = null
  error.value = ''
  ignoredFiles.value = 0
  forgetActiveImportBatch(window.localStorage)
}

onMounted(() => {
  const batchId = activeImportBatchId(window.localStorage)
  if (batchId) {
    restoredBatch.value = true
    void resumeTracking(batchId)
  }
})

onBeforeUnmount(() => {
  trackingController?.abort()
})
</script>

<template>
  <section class="mx-auto max-w-5xl">
    <h1 class="font-serif text-4xl text-purple md:text-5xl">Importar matrizes</h1>
    <p class="mt-2 text-muted">
      Selecione uma pasta, vários arquivos ou arraste suas matrizes .PES para cadastrar o acervo.
    </p>

    <div v-if="report" class="mt-9 space-y-6">
      <div class="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
        <div class="flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
          <div>
            <CheckCircle2 v-if="batchFinished" class="text-sage" :size="44" />
            <LoadingSpinner v-else class="text-terracotta" />
            <h2 class="mt-3 font-serif text-3xl text-purple">{{ reportTitle }}</h2>
            <p class="mt-1 text-muted">{{ report.nome_lote }}</p>
          </div>
          <div class="grid grid-cols-2 gap-3 text-center sm:grid-cols-5">
            <div class="rounded-2xl bg-cream px-4 py-3">
              <strong class="block text-2xl text-purple">{{ report.arquivos_processados }}</strong>
              <span class="text-xs text-muted">processados</span>
            </div>
            <div class="rounded-2xl bg-green-50 px-4 py-3">
              <strong class="block text-2xl text-green-700">{{ report.arquivos_importados }}</strong>
              <span class="text-xs text-green-700">importados</span>
            </div>
            <div class="rounded-2xl bg-amber-50 px-4 py-3">
              <strong class="block text-2xl text-amber-800">{{ report.arquivos_duplicados }}</strong>
              <span class="text-xs text-amber-800">duplicados</span>
            </div>
            <div class="rounded-2xl bg-red-50 px-4 py-3">
              <strong class="block text-2xl text-red-700">{{ report.arquivos_invalidos }}</strong>
              <span class="text-xs text-red-700">inválidos</span>
            </div>
            <div class="rounded-2xl bg-red-50 px-4 py-3">
              <strong class="block text-2xl text-red-700">{{ report.arquivos_com_erro }}</strong>
              <span class="text-xs text-red-700">erros</span>
            </div>
          </div>
        </div>

        <div
          v-if="error"
          class="mt-5 flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-800"
          role="alert"
        >
          <AlertCircle :size="19" class="shrink-0" />
          {{ error }}
        </div>

        <div v-if="!batchFinished" class="mt-7" aria-live="polite">
          <div class="mb-2 flex justify-between text-sm text-muted">
            <span>{{ report.arquivos_processados }} de {{ report.total_arquivos }} arquivos processados</span>
            <span>{{ batchProgress }}%</span>
          </div>
          <div class="h-2 overflow-hidden rounded-full bg-line">
            <div
              class="h-full bg-terracotta transition-all"
              :style="{ width: `${batchProgress}%` }"
            ></div>
          </div>
          <p class="mt-2 text-xs text-muted">
            O acompanhamento está vinculado ao lote {{ report.id }} e pode ser retomado após uma
            interrupção.
          </p>
          <button
            v-if="restoredBatch && pendingFiles"
            type="button"
            class="mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900"
            @click="finalizePendingFiles"
          >
            Encerrar {{ pendingFiles }} {{ pendingFiles === 1 ? 'upload pendente' : 'uploads pendentes' }}
          </button>
        </div>

        <div class="mt-7 max-h-[420px] space-y-2 overflow-y-auto pr-1">
          <article
            v-for="item in report.itens"
            :key="item.id"
            class="flex items-start gap-3 rounded-xl border border-line p-3"
          >
            <FileCheck2 v-if="item.status === 'importado'" class="shrink-0 text-sage" :size="20" />
            <LoadingSpinner v-else-if="item.status === 'processando'" class="shrink-0 text-blue-700" />
            <FileX2 v-else class="shrink-0 text-red-600" :size="20" />
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium text-ink">{{ item.nome_arquivo }}</p>
              <p v-if="item.caminho_relativo" class="truncate text-xs text-muted">
                {{ item.caminho_relativo }}
              </p>
              <p v-if="item.motivo_falha" class="mt-1 text-xs text-red-700">
                {{ item.motivo_falha }}
              </p>
            </div>
            <span
              :class="['rounded-full px-2 py-1 text-xs font-semibold', itemStatusClass(item.status)]"
            >
              {{ itemStatusLabel(item.status) }}
            </span>
          </article>
        </div>

        <div v-if="batchFinished" class="mt-7 flex flex-wrap gap-3">
          <button class="primary-button" @click="router.push('/')">Ver no catálogo</button>
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-line px-5 py-3 font-semibold text-purple"
            @click="reset"
          >
            <RotateCcw :size="18" />
            Importar outro lote
          </button>
        </div>
      </div>
    </div>

    <form
      v-else
      class="mt-9 rounded-3xl border border-line bg-white p-5 shadow-sm md:p-8"
      @submit.prevent="submit"
    >
      <div
        :class="[
          'flex min-h-64 flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition',
          dragging ? 'border-terracotta bg-[#FFF7F3]' : 'border-line bg-cream',
        ]"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="handleDrop"
      >
        <UploadCloud :size="48" class="text-terracotta" />
        <strong class="mt-4 text-lg text-purple">Arraste seus arquivos .PES aqui</strong>
        <span class="mt-1 text-sm text-muted">ou escolha arquivos e pastas no computador</span>

        <div class="mt-6 flex flex-wrap justify-center gap-3">
          <button
            v-if="desktop"
            type="button"
            class="primary-button"
            :disabled="sending || scanningFolder"
            @click="selectDesktopFolder"
          >
            <LoadingSpinner v-if="scanningFolder" />
            <FolderOpen v-else :size="18" />
            {{ scanningFolder ? 'Lendo pasta…' : 'Selecionar pasta do computador' }}
          </button>
          <label class="primary-button cursor-pointer">
            <FileCheck2 :size="18" />
            Selecionar arquivos
            <input
              class="sr-only"
              type="file"
              accept=".pes,.PES"
              multiple
              :disabled="sending"
              @change="handleInput"
            />
          </label>
          <label
            v-if="!desktop"
            class="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-line bg-white px-5 py-3 font-semibold text-purple"
          >
            <FolderOpen :size="18" />
            Selecionar pasta
            <input
              class="sr-only"
              type="file"
              accept=".pes,.PES"
              multiple
              webkitdirectory
              :disabled="sending"
              @change="handleInput"
            />
          </label>
        </div>
      </div>

      <div
        v-if="emptySelectedFolder"
        class="mt-5 flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-800"
        role="status"
      >
        <AlertCircle :size="19" class="shrink-0" />
        A pasta “{{ selectedFolderName }}” não contém arquivos .PES.
      </div>

      <div
        v-if="unreadableEntries"
        class="mt-5 flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-800"
        role="status"
      >
        <AlertCircle :size="19" class="shrink-0" />
        {{ unreadableEntries }}
        {{ unreadableEntries === 1 ? 'item não pôde ser lido' : 'itens não puderam ser lidos' }}
        e foi ignorado. Os demais arquivos continuam disponíveis.
      </div>

      <div v-if="selectedFiles.length" class="mt-6 rounded-2xl border border-line">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4">
          <div>
            <strong class="text-purple">
              {{ selectedFiles.length }} {{ selectedFiles.length === 1 ? 'arquivo selecionado' : 'arquivos selecionados' }}
            </strong>
            <p class="mt-0.5 text-xs text-muted">
              {{ formatSize(totalSize) }}
              <span v-if="selectedFolderName"> · pasta {{ selectedFolderName }}</span>
              <span v-if="hasRelativePaths"> · caminhos da pasta capturados</span>
            </p>
          </div>
          <button
            type="button"
            class="text-sm font-medium text-red-600"
            :disabled="sending"
            @click="clearSelection"
          >
            Cancelar seleção
          </button>
        </div>

        <div class="max-h-72 divide-y divide-line overflow-y-auto">
          <div
            v-for="(selected, index) in selectedFiles"
            :key="selected.key"
            class="flex items-center gap-3 p-3"
          >
            <FileCheck2 class="shrink-0 text-sage" :size="19" />
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium">{{ selected.name }}</p>
              <p class="truncate text-xs text-muted">
                {{ selected.relativePath }} · {{ formatSize(selected.size) }}
              </p>
            </div>
            <button
              type="button"
              class="rounded-lg p-2 text-muted hover:bg-red-50 hover:text-red-600"
              :aria-label="`Remover ${selected.name}`"
              @click="removeFile(index)"
            >
              <Trash2 :size="17" />
            </button>
          </div>
        </div>
      </div>

      <p v-if="ignoredFiles" class="mt-3 text-xs text-muted">
        {{ ignoredFiles }} {{ ignoredFiles === 1 ? 'arquivo foi ignorado' : 'arquivos foram ignorados' }} por não possuir formato .PES.
      </p>

      <div class="mt-7 grid gap-5 md:grid-cols-2">
        <label class="text-sm font-medium text-purple">
          Nome do lote <span class="font-normal text-muted">(opcional)</span>
          <input
            v-model="batchName"
            class="field mt-2"
            maxlength="255"
            placeholder="Ex.: Matrizes de flores"
            :disabled="sending"
          />
        </label>
        <label class="text-sm font-medium text-purple">
          Identificação da origem <span class="font-normal text-muted">(opcional)</span>
          <input
            v-model="origin"
            class="field mt-2"
            maxlength="255"
            placeholder="Ex.: Pendrive Azul ou Acervo antigo"
            :disabled="sending"
          />
        </label>
      </div>

      <div
        v-if="error"
        class="mt-5 flex items-start gap-2 rounded-xl bg-red-50 p-4 text-sm text-red-700"
        role="alert"
      >
        <AlertCircle :size="19" class="shrink-0" />
        {{ error }}
      </div>

      <div v-if="sending" class="mt-6" aria-live="polite">
        <div class="mb-2 flex justify-between text-sm text-muted">
          <span>
            {{ preparingFiles
              ? 'Lendo arquivos da pasta selecionada…'
              : uploadProgress < 100
                ? 'Enviando arquivos…'
                : 'Processando matrizes e gerando previews…' }}
          </span>
          <span v-if="!preparingFiles">{{ uploadProgress }}%</span>
        </div>
        <div class="h-2 overflow-hidden rounded-full bg-line">
          <div
            class="h-full bg-terracotta transition-all"
            :style="{ width: `${Math.max(uploadProgress, 5)}%` }"
          ></div>
        </div>
        <p class="mt-2 text-xs text-muted">Cada arquivo é processado separadamente. Uma falha não interrompe o lote.</p>
      </div>

      <div class="mt-7 flex flex-wrap items-center gap-3">
        <button class="primary-button" :disabled="!selectedFiles.length || sending">
          <LoadingSpinner v-if="sending" />
          <UploadCloud v-else :size="19" />
          {{ sending ? 'Processando lote…' : `Importar ${selectedFiles.length || ''} matrizes` }}
        </button>
      </div>
    </form>
  </section>
</template>

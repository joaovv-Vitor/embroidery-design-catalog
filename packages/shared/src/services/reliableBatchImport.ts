import type { PesImportCandidate } from '../platform/importSelection'
import type { ImportacaoLote, ItemImportacaoLote } from '../types/api'
import {
  runWithConcurrency,
  type CreateReliableBatchData,
  type UploadProgressHandler,
} from './importService'

export const IMPORT_UPLOAD_CONCURRENCY = 3
export const IMPORT_POLL_INTERVAL_MS = 1500
export const ACTIVE_IMPORT_BATCH_KEY = 'catalogo-bordados:active-import-batch'

const TERMINAL_BATCH_STATUSES = new Set(['concluido', 'concluido_com_erros'])
const TERMINAL_ITEM_STATUSES = new Set(['importado', 'duplicado', 'invalido', 'erro'])

export interface ReliableImportClient {
  createBatch(data: CreateReliableBatchData): Promise<ImportacaoLote>
  uploadBatchFile(
    batchId: number,
    itemId: number,
    file: File,
    onProgress?: UploadProgressHandler,
  ): Promise<ItemImportacaoLote>
  markBatchItemFailed(batchId: number, itemId: number, motivo: string): Promise<ItemImportacaoLote>
  getBatch(batchId: number): Promise<ImportacaoLote>
}

export interface ReliableBatchCallbacks {
  onBatch(batch: ImportacaoLote): void
  onFileUploadProgress?(itemId: number, progress: number): void
}

export function isImportBatchTerminal(batch: ImportacaoLote): boolean {
  return TERMINAL_BATCH_STATUSES.has(batch.status)
}

export function activeImportBatchId(storage: Storage): number | null {
  const value = Number(storage.getItem(ACTIVE_IMPORT_BATCH_KEY))
  return Number.isInteger(value) && value > 0 ? value : null
}

export function rememberActiveImportBatch(storage: Storage, batchId: number): void {
  storage.setItem(ACTIVE_IMPORT_BATCH_KEY, String(batchId))
}

export function forgetActiveImportBatch(storage: Storage): void {
  storage.removeItem(ACTIVE_IMPORT_BATCH_KEY)
}

export async function uploadReliableBatch(
  client: ReliableImportClient,
  candidates: PesImportCandidate[],
  data: Omit<CreateReliableBatchData, 'arquivos'>,
  callbacks: ReliableBatchCallbacks,
): Promise<ImportacaoLote> {
  const created = await client.createBatch({
    ...data,
    arquivos: candidates.map((candidate) => ({
      nome_arquivo: candidate.name,
      caminho_relativo: candidate.relativePath,
    })),
  })
  callbacks.onBatch(created)

  const tasks = created.itens.map((item, index) => async () => {
    const candidate = candidates[index]
    if (!candidate) {
      await client.markBatchItemFailed(
        created.id,
        item.id,
        'O arquivo selecionado não corresponde ao item criado no lote.',
      )
      callbacks.onBatch(await client.getBatch(created.id))
      return
    }

    let file: File
    try {
      file = await candidate.readFile()
    } catch {
      await client.markBatchItemFailed(
        created.id,
        item.id,
        'O arquivo não pôde ser lido no computador.',
      )
      callbacks.onBatch(await client.getBatch(created.id))
      return
    }

    await uploadWithStatusRecovery(client, created.id, item.id, file, callbacks)
    callbacks.onBatch(await client.getBatch(created.id))
  })

  const results = await runWithConcurrency(tasks, IMPORT_UPLOAD_CONCURRENCY)
  const latest = await client.getBatch(created.id)
  const rejected = results.find(
    (result): result is PromiseRejectedResult => result.status === 'rejected',
  )
  if (rejected && !isImportBatchTerminal(latest)) throw rejected.reason
  return latest
}

export async function pollImportBatch(
  client: ReliableImportClient,
  batchId: number,
  onBatch: (batch: ImportacaoLote) => void,
  signal?: AbortSignal,
): Promise<ImportacaoLote> {
  while (true) {
    const batch = await client.getBatch(batchId)
    onBatch(batch)
    if (isImportBatchTerminal(batch) || signal?.aborted) return batch
    await wait(IMPORT_POLL_INTERVAL_MS, signal)
  }
}

async function uploadWithStatusRecovery(
  client: ReliableImportClient,
  batchId: number,
  itemId: number,
  file: File,
  callbacks: ReliableBatchCallbacks,
): Promise<void> {
  try {
    await client.uploadBatchFile(
      batchId,
      itemId,
      file,
      progress => callbacks.onFileUploadProgress?.(itemId, progress),
    )
    return
  } catch (firstError) {
    const latest = await client.getBatch(batchId)
    const currentItem = latest.itens.find((item) => item.id === itemId)
    callbacks.onBatch(latest)

    if (currentItem && TERMINAL_ITEM_STATUSES.has(currentItem.status)) return
    if (currentItem?.status === 'processando') {
      await waitForItemTerminal(client, batchId, itemId, callbacks.onBatch)
      return
    }

    try {
      await client.uploadBatchFile(
        batchId,
        itemId,
        file,
        progress => callbacks.onFileUploadProgress?.(itemId, progress),
      )
    } catch {
      const afterRetry = await client.getBatch(batchId)
      const retriedItem = afterRetry.itens.find((item) => item.id === itemId)
      callbacks.onBatch(afterRetry)
      if (retriedItem && TERMINAL_ITEM_STATUSES.has(retriedItem.status)) return
      if (retriedItem?.status === 'processando') {
        await waitForItemTerminal(client, batchId, itemId, callbacks.onBatch)
        return
      }
      await client.markBatchItemFailed(
        batchId,
        itemId,
        'Não foi possível enviar o arquivo após duas tentativas.',
      )
      throw firstError
    }
  }
}

async function waitForItemTerminal(
  client: ReliableImportClient,
  batchId: number,
  itemId: number,
  onBatch: (batch: ImportacaoLote) => void,
): Promise<void> {
  while (true) {
    await wait(IMPORT_POLL_INTERVAL_MS)
    const batch = await client.getBatch(batchId)
    onBatch(batch)
    const item = batch.itens.find((current) => current.id === itemId)
    if (!item || TERMINAL_ITEM_STATUSES.has(item.status)) return
  }
}

function wait(milliseconds: number, signal?: AbortSignal): Promise<void> {
  if (signal?.aborted) return Promise.resolve()
  return new Promise((resolve) => {
    const timeout = window.setTimeout(resolve, milliseconds)
    signal?.addEventListener('abort', () => {
      window.clearTimeout(timeout)
      resolve()
    }, { once: true })
  })
}

import type { AxiosInstance } from 'axios'

import type {
  ImportacaoArquivo,
  ImportacaoLote,
  ItemImportacaoLote,
} from '../types/api'

export interface SingleImportData { caminho_relativo?:string; identificacao_origem?:string }
export interface BatchImportData { caminhos_relativos:string[]; identificacao_origem?:string; nome_lote?:string }
export interface ReliableBatchFile { nome_arquivo:string; caminho_relativo:string|null }
export interface CreateReliableBatchData {
  arquivos:ReliableBatchFile[]
  identificacao_origem?:string
  nome_lote?:string
}
export type UploadProgressHandler = (progress: number) => void

export function createImportService(api: AxiosInstance) {
  return {
    async single(file: File, data: SingleImportData, onProgress: UploadProgressHandler): Promise<ImportacaoArquivo> {
      const form = new FormData()
      form.append('arquivo', file)
      if (data.caminho_relativo) form.append('caminho_relativo', data.caminho_relativo)
      if (data.identificacao_origem) form.append('identificacao_origem', data.identificacao_origem)
      return (await api.post<ImportacaoArquivo>('/importacoes/arquivo', form, { onUploadProgress:event => onProgress(event.total ? Math.round((event.loaded / event.total) * 100) : 0) })).data
    },
    async batch(files: File[], data: BatchImportData, onProgress: UploadProgressHandler): Promise<ImportacaoLote> {
      const form = new FormData()
      files.forEach((file) => form.append('arquivos', file, file.name))
      form.append('caminhos_relativos', JSON.stringify(data.caminhos_relativos))
      if (data.identificacao_origem) form.append('identificacao_origem', data.identificacao_origem)
      if (data.nome_lote) form.append('nome_lote', data.nome_lote)
      return (await api.post<ImportacaoLote>('/importacoes/lote', form, { onUploadProgress:event => onProgress(event.total ? Math.round((event.loaded / event.total) * 100) : 0) })).data
    },
    async createBatch(data: CreateReliableBatchData): Promise<ImportacaoLote> {
      return (await api.post<ImportacaoLote>('/importacoes/lotes', data)).data
    },
    async uploadBatchFile(
      batchId: number,
      itemId: number,
      file: File,
      onProgress?: UploadProgressHandler,
    ): Promise<ItemImportacaoLote> {
      const form = new FormData()
      form.append('arquivo', file, file.name)
      return (await api.post<ItemImportacaoLote>(
        `/importacoes/lotes/${batchId}/itens/${itemId}/arquivo`,
        form,
        {
          onUploadProgress: event => onProgress?.(
            event.total ? Math.round((event.loaded / event.total) * 100) : 0,
          ),
        },
      )).data
    },
    async markBatchItemFailed(
      batchId: number,
      itemId: number,
      motivo: string,
    ): Promise<ItemImportacaoLote> {
      return (await api.post<ItemImportacaoLote>(
        `/importacoes/lotes/${batchId}/itens/${itemId}/falha`,
        { status: 'erro', motivo },
      )).data
    },
    async getBatch(batchId: number): Promise<ImportacaoLote> {
      return (await api.get<ImportacaoLote>(`/importacoes/${batchId}`)).data
    },
    async finalizePendingBatchItems(batchId: number): Promise<ImportacaoLote> {
      return (await api.post<ImportacaoLote>(
        `/importacoes/lotes/${batchId}/finalizar-pendentes`,
      )).data
    },
  }
}

export async function runWithConcurrency<T>(
  tasks: Array<() => Promise<T>>,
  concurrency: number,
): Promise<PromiseSettledResult<T>[]> {
  const results: PromiseSettledResult<T>[] = new Array(tasks.length)
  let nextIndex = 0

  async function worker(): Promise<void> {
    while (nextIndex < tasks.length) {
      const index = nextIndex
      nextIndex += 1
      try {
        results[index] = { status: 'fulfilled', value: await tasks[index]() }
      } catch (reason) {
        results[index] = { status: 'rejected', reason }
      }
    }
  }

  const workerCount = Math.min(Math.max(1, concurrency), tasks.length)
  await Promise.all(Array.from({ length: workerCount }, worker))
  return results
}

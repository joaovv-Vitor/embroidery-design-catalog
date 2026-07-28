import { describe, expect, it, vi } from 'vitest'

import type { PesImportCandidate } from '../platform/importSelection'
import type { ImportacaoLote, ItemImportacaoLote } from '../types/api'
import { IMPORT_UPLOAD_CONCURRENCY, uploadReliableBatch } from './reliableBatchImport'

function createBatch(total: number): ImportacaoLote {
  return {
    id: 42,
    nome_lote: 'Teste',
    status: 'aguardando',
    total_arquivos: total,
    arquivos_processados: 0,
    arquivos_importados: 0,
    arquivos_duplicados: 0,
    arquivos_invalidos: 0,
    arquivos_com_erro: 0,
    arquivos_com_falha: 0,
    iniciado_em: '',
    finalizado_em: null,
    itens: Array.from({ length: total }, (_, index) => ({
      id: index + 1,
      nome_arquivo: `arquivo-${index + 1}.pes`,
      caminho_relativo: `pasta/arquivo-${index + 1}.pes`,
      status: 'aguardando',
      matriz_id: null,
      motivo_falha: null,
    })),
  }
}

function candidates(total: number): PesImportCandidate[] {
  return Array.from({ length: total }, (_, index) => {
    const name = `arquivo-${index + 1}.pes`
    return {
      key: name,
      name,
      relativePath: `pasta/${name}`,
      size: 3,
      lastModified: 0,
      readFile: async () => new File(['pes'], name),
    }
  })
}

describe('reliable batch import', () => {
  it('limits simultaneous file uploads and reports real progress', async () => {
    const batch = createBatch(8)
    let activeUploads = 0
    let maximumActiveUploads = 0
    const progress: number[] = []

    const result = await uploadReliableBatch(
      {
        createBatch: async () => batch,
        uploadBatchFile: async (_batchId, itemId) => {
          activeUploads += 1
          maximumActiveUploads = Math.max(maximumActiveUploads, activeUploads)
          await new Promise((resolve) => setTimeout(resolve, 5))
          activeUploads -= 1
          const item = batch.itens.find((current) => current.id === itemId) as ItemImportacaoLote
          item.status = 'importado'
          batch.arquivos_processados += 1
          batch.arquivos_importados += 1
          if (batch.arquivos_processados === batch.total_arquivos) {
            batch.status = 'concluido'
            batch.finalizado_em = new Date().toISOString()
          } else {
            batch.status = 'processando'
          }
          return item
        },
        markBatchItemFailed: async () => {
          throw new Error('unexpected local failure')
        },
        getBatch: async () => batch,
      },
      candidates(8),
      {},
      {
        onBatch: (current) => progress.push(current.arquivos_processados),
      },
    )

    expect(maximumActiveUploads).toBe(IMPORT_UPLOAD_CONCURRENCY)
    expect(result.status).toBe('concluido')
    expect(result.arquivos_processados).toBe(8)
    expect(progress).toContain(3)
    expect(progress.at(-1)).toBe(8)
  })

  it('follows server processing after a browser timeout without marking the item as failed', async () => {
    vi.useFakeTimers()
    const batch = createBatch(1)
    const markFailed = vi.fn()
    let statusChecks = 0

    try {
      const importPromise = uploadReliableBatch(
        {
          createBatch: async () => batch,
          uploadBatchFile: async () => {
            throw new Error('timeout')
          },
          markBatchItemFailed: markFailed,
          getBatch: async () => {
            statusChecks += 1
            const item = batch.itens[0] as ItemImportacaoLote
            if (statusChecks === 1) {
              item.status = 'processando'
              batch.status = 'processando'
            } else {
              item.status = 'importado'
              batch.status = 'concluido'
              batch.arquivos_processados = 1
              batch.arquivos_importados = 1
            }
            return batch
          },
        },
        candidates(1),
        {},
        { onBatch: () => undefined },
      )

      await vi.runAllTimersAsync()
      const result = await importPromise

      expect(result.status).toBe('concluido')
      expect(markFailed).not.toHaveBeenCalled()
    } finally {
      vi.useRealTimers()
    }
  })
})

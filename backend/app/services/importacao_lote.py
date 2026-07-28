from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from fastapi import UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.models import ArquivoBackup, Desenho, Importacao, ItemImportacao, Matriz, OrigemImportacao
from app.schemas.importacao import ImportacaoStatus, ItemImportacaoStatus
from app.services.pes_processor import PesMetadata, PesProcessingError, PesProcessor
from app.services.storage import ObjectStorage

logger = logging.getLogger(__name__)
TERMINAL_ITEM_STATUSES = {
    ItemImportacaoStatus.IMPORTADO,
    ItemImportacaoStatus.DUPLICADO,
    ItemImportacaoStatus.INVALIDO,
    ItemImportacaoStatus.ERRO,
}


class ImportacaoArquivoError(Exception):
    """Expected error while importing a single file."""


@dataclass(frozen=True)
class ItemImportado:
    id: int
    nome_arquivo: str
    caminho_relativo: str | None
    status: str
    matriz_id: int | None
    motivo_falha: str | None
    desenho_id: int | None = None
    nome: str | None = None
    largura_mm: float | None = None
    altura_mm: float | None = None
    quantidade_pontos: int | None = None
    quantidade_cores: int | None = None


@dataclass(frozen=True)
class ItemImportadoSucesso:
    id: int
    nome_arquivo: str
    caminho_relativo: str | None
    status: str
    matriz_id: int
    desenho_id: int
    nome: str
    largura_mm: float
    altura_mm: float
    quantidade_pontos: int
    quantidade_cores: int


@dataclass(frozen=True)
class ResultadoImportacaoLote:
    id: int
    nome_lote: str
    status: str
    total_arquivos: int
    arquivos_processados: int
    arquivos_importados: int
    arquivos_duplicados: int
    arquivos_invalidos: int
    arquivos_com_erro: int
    arquivos_com_falha: int
    iniciado_em: datetime
    finalizado_em: datetime | None
    itens: list[ItemImportado]


class ImportacaoLoteService:
    def __init__(
        self,
        settings: Settings | None = None,
        processor: PesProcessor | None = None,
        storage: ObjectStorage | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.processor = processor or PesProcessor()
        self.storage = storage or ObjectStorage(self.settings)

    async def importar(
        self,
        session: AsyncSession,
        arquivos: list[UploadFile],
        caminhos_relativos: list[str] | None,
        identificacao_origem: str | None,
        nome_lote: str | None,
    ) -> ResultadoImportacaoLote:
        self._validate_relative_paths(arquivos, caminhos_relativos)
        importacao, _ = await self._create_importacao(
            session,
            arquivos,
            identificacao_origem,
            nome_lote,
            caminhos_relativos,
        )
        importacao_id = importacao.id
        resultados: list[ItemImportado] = []
        for arquivo, item in zip(arquivos, importacao.itens, strict=True):
            resultados.append(
                await self.processar_item(
                    session,
                    importacao_id,
                    item.id,
                    arquivo,
                )
            )

        resultado = await self.obter_resultado(session, importacao_id)
        return replace(resultado, itens=resultados)

    async def importar_arquivo(
        self,
        session: AsyncSession,
        arquivo: UploadFile,
        caminho_relativo: str | None,
        identificacao_origem: str | None,
    ) -> tuple[ResultadoImportacaoLote, ItemImportadoSucesso]:
        nome_arquivo = Path(arquivo.filename or "arquivo-sem-nome").name
        resultado_criado = await self.criar_lote(
            session,
            [(nome_arquivo, caminho_relativo)],
            identificacao_origem,
            Path(nome_arquivo).stem,
        )
        item = await self.processar_item(
            session,
            resultado_criado.id,
            resultado_criado.itens[0].id,
            arquivo,
        )
        resultado = replace(
            await self.obter_resultado(session, resultado_criado.id),
            itens=[item],
        )
        if item.status != ItemImportacaoStatus.IMPORTADO:
            raise ImportacaoArquivoError(item.motivo_falha or "Não foi possível importar o arquivo.")
        if None in {
            item.desenho_id,
            item.matriz_id,
            item.nome,
            item.largura_mm,
            item.altura_mm,
            item.quantidade_pontos,
            item.quantidade_cores,
        }:
            raise ImportacaoArquivoError("Resultado da importação incompleto.")
        return resultado, item # pyright: ignore[reportReturnType]

    async def criar_lote(
        self,
        session: AsyncSession,
        arquivos: list[tuple[str, str | None]],
        identificacao_origem: str | None,
        nome_lote: str | None,
    ) -> ResultadoImportacaoLote:
        if not arquivos:
            raise ImportacaoArquivoError("Informe pelo menos um arquivo .PES.")

        origem = None
        if identificacao_origem:
            origem = OrigemImportacao(
                identificacao=identificacao_origem,
                tipo="pasta" if any(path for _, path in arquivos) else "arquivos",
            )

        importacao = Importacao(
            nome_lote=nome_lote or f"Importação de {datetime.now(timezone.utc):%d/%m/%Y %H:%M}",
            status=ImportacaoStatus.AGUARDANDO,
            total_arquivos=len(arquivos),
            origem_importacao=origem,
            itens=[
                ItemImportacao(
                    nome_arquivo=Path(nome).name,
                    caminho_relativo=caminho,
                    status=ItemImportacaoStatus.AGUARDANDO,
                )
                for nome, caminho in arquivos
            ],
        )
        session.add(importacao)
        await session.commit()
        return await self.obter_resultado(session, importacao.id)

    async def processar_item(
        self,
        session: AsyncSession,
        importacao_id: int,
        item_id: int,
        arquivo: UploadFile,
    ) -> ItemImportado:
        item = await session.scalar(
            select(ItemImportacao).where(
                ItemImportacao.id == item_id,
                ItemImportacao.importacao_id == importacao_id,
            )
        )
        if item is None:
            raise ImportacaoArquivoError("Item de importação não encontrado.")
        if item.status in TERMINAL_ITEM_STATUSES:
            return self._to_item_importado(item)
        if item.status == ItemImportacaoStatus.PROCESSANDO:
            raise ImportacaoArquivoError("Este arquivo já está sendo processado.")

        nome_recebido = Path(arquivo.filename or "").name
        if nome_recebido != item.nome_arquivo:
            raise ImportacaoArquivoError("O arquivo enviado não corresponde ao item do lote.")

        claimed_item_id = await session.scalar(
            update(ItemImportacao)
            .where(
                ItemImportacao.id == item_id,
                ItemImportacao.importacao_id == importacao_id,
                ItemImportacao.status == ItemImportacaoStatus.AGUARDANDO,
            )
            .values(
                status=ItemImportacaoStatus.PROCESSANDO,
                motivo_falha=None,
            )
            .returning(ItemImportacao.id)
        )
        if claimed_item_id is None:
            await session.refresh(item)
            if item.status in TERMINAL_ITEM_STATUSES:
                return self._to_item_importado(item)
            raise ImportacaoArquivoError("Este arquivo já está sendo processado.")

        importacao = await session.get(Importacao, importacao_id)
        if importacao is None:
            raise ImportacaoArquivoError("Importação não encontrada.")

        importacao.status = ImportacaoStatus.PROCESSANDO
        await session.commit()

        result = await self._importar_arquivo(
            session,
            importacao_id,
            importacao.origem_importacao_id,
            arquivo,
            item.caminho_relativo,
            item_id=item.id,
        )
        await self._atualizar_status_lote(session, importacao_id)
        return result

    async def registrar_falha_item(
        self,
        session: AsyncSession,
        importacao_id: int,
        item_id: int,
        status_item: str,
        motivo: str,
    ) -> ItemImportado:
        item = await session.scalar(
            select(ItemImportacao).where(
                ItemImportacao.id == item_id,
                ItemImportacao.importacao_id == importacao_id,
            )
        )
        if item is None:
            raise ImportacaoArquivoError("Item de importação não encontrado.")
        if item.status in TERMINAL_ITEM_STATUSES:
            return self._to_item_importado(item)
        if item.status == ItemImportacaoStatus.PROCESSANDO:
            raise ImportacaoArquivoError("Este arquivo já está sendo processado.")

        normalized_status = ItemImportacaoStatus(status_item)
        if normalized_status not in {
            ItemImportacaoStatus.INVALIDO,
            ItemImportacaoStatus.ERRO,
        }:
            raise ImportacaoArquivoError("Status de falha inválido.")
        updated_item_id = await session.scalar(
            update(ItemImportacao)
            .where(
                ItemImportacao.id == item_id,
                ItemImportacao.importacao_id == importacao_id,
                ItemImportacao.status == ItemImportacaoStatus.AGUARDANDO,
            )
            .values(
                status=normalized_status,
                motivo_falha=motivo,
                processado_em=datetime.now(timezone.utc),
            )
            .returning(ItemImportacao.id)
        )
        if updated_item_id is None:
            await session.refresh(item)
            if item.status in TERMINAL_ITEM_STATUSES:
                return self._to_item_importado(item)
            raise ImportacaoArquivoError("Este arquivo já está sendo processado.")
        await session.commit()
        await self._atualizar_status_lote(session, importacao_id)
        return self._to_item_importado(item)

    async def finalizar_itens_pendentes(
        self,
        session: AsyncSession,
        importacao_id: int,
    ) -> ResultadoImportacaoLote:
        importacao = await session.get(Importacao, importacao_id)
        if importacao is None:
            raise ImportacaoArquivoError("Importação não encontrada.")

        await session.execute(
            update(ItemImportacao)
            .where(
                ItemImportacao.importacao_id == importacao_id,
                ItemImportacao.status == ItemImportacaoStatus.AGUARDANDO,
            )
            .values(
                status=ItemImportacaoStatus.ERRO,
                motivo_falha="O upload não foi concluído antes da interrupção do navegador.",
                processado_em=datetime.now(timezone.utc),
            )
        )
        await session.commit()
        await self._atualizar_status_lote(session, importacao_id)
        return await self.obter_resultado(session, importacao_id)

    async def obter_resultado(
        self,
        session: AsyncSession,
        importacao_id: int,
    ) -> ResultadoImportacaoLote:
        importacao = await session.scalar(
            select(Importacao)
            .where(Importacao.id == importacao_id)
            .options(selectinload(Importacao.itens))
        )
        if importacao is None:
            raise ImportacaoArquivoError("Importação não encontrada.")

        itens = [self._to_item_importado(item) for item in importacao.itens]
        counts = self._status_counts(itens)
        return ResultadoImportacaoLote(
            id=importacao.id,
            nome_lote=importacao.nome_lote,
            status=importacao.status,
            total_arquivos=importacao.total_arquivos,
            arquivos_processados=sum(counts.values()),
            arquivos_importados=counts[ItemImportacaoStatus.IMPORTADO],
            arquivos_duplicados=counts[ItemImportacaoStatus.DUPLICADO],
            arquivos_invalidos=counts[ItemImportacaoStatus.INVALIDO],
            arquivos_com_erro=counts[ItemImportacaoStatus.ERRO],
            arquivos_com_falha=(
                counts[ItemImportacaoStatus.DUPLICADO]
                + counts[ItemImportacaoStatus.INVALIDO]
                + counts[ItemImportacaoStatus.ERRO]
            ),
            iniciado_em=importacao.iniciado_em,
            finalizado_em=importacao.finalizado_em,
            itens=itens,
        )

    async def _create_importacao(
        self,
        session: AsyncSession,
        arquivos: list[UploadFile],
        identificacao_origem: str | None,
        nome_lote: str | None,
        caminhos_relativos: list[str] | None,
    ) -> tuple[Importacao, int | None]:
        descriptors = [
            (
                Path(arquivo.filename or "arquivo-sem-nome").name,
                caminhos_relativos[index] if caminhos_relativos else None,
            )
            for index, arquivo in enumerate(arquivos)
        ]
        resultado = await self.criar_lote(
            session,
            descriptors,
            identificacao_origem,
            nome_lote,
        )
        importacao = await session.scalar(
            select(Importacao)
            .where(Importacao.id == resultado.id)
            .options(selectinload(Importacao.itens))
        )
        if importacao is None:
            raise ImportacaoArquivoError("Não foi possível criar a importação.")
        return importacao, importacao.origem_importacao_id

    async def _importar_arquivo(
        self,
        session: AsyncSession,
        importacao_id: int,
        origem_id: int | None,
        arquivo: UploadFile,
        caminho_relativo: str | None,
        item_id: int | None = None,
    ) -> ItemImportado:
        nome_arquivo = Path(arquivo.filename or "arquivo-sem-nome").name
        uploaded_keys: list[str] = []

        try:
            self._validate_file_name(nome_arquivo)
            with TemporaryDirectory(prefix="importacao-pes-") as directory:
                pes_path = Path(directory) / nome_arquivo
                preview_path = Path(directory) / "preview.png"
                await asyncio.to_thread(self._save_upload, arquivo.file, pes_path)
                metadata = await asyncio.to_thread(self.processor.process, pes_path, preview_path)

                duplicate_id = await session.scalar(
                    select(ArquivoBackup.id).where(ArquivoBackup.hash_sha256 == metadata.hash_sha256)
                )
                if duplicate_id is not None:
                    return await self._persist_failure(
                        session,
                        importacao_id,
                        nome_arquivo,
                        caminho_relativo,
                        "Esta matriz já foi importada anteriormente.",
                        item_id=item_id,
                        status_item=ItemImportacaoStatus.DUPLICADO,
                    )

                await asyncio.to_thread(self.storage.ensure_bucket)
                design_key = await asyncio.to_thread(self.storage.upload_design, pes_path)
                uploaded_keys.append(design_key)
                preview_key = await asyncio.to_thread(self.storage.upload_preview, preview_path)
                uploaded_keys.append(preview_key)

                return await self._persist_success(
                    session,
                    importacao_id,
                    origem_id,
                    nome_arquivo,
                    caminho_relativo,
                    metadata,
                    design_key,
                    preview_key,
                    arquivo.content_type,
                    item_id=item_id,
                )
        except ImportacaoArquivoError as error:
            reason = str(error)
            status_item = ItemImportacaoStatus.INVALIDO
        except PesProcessingError as error:
            reason = str(error)
            status_item = ItemImportacaoStatus.INVALIDO
        except IntegrityError:
            reason = "Esta matriz já foi importada anteriormente."
            status_item = ItemImportacaoStatus.DUPLICADO
        except Exception:
            logger.exception("Erro ao importar o arquivo %s", nome_arquivo)
            reason = "Não foi possível processar este arquivo."
            status_item = ItemImportacaoStatus.ERRO

        await self._delete_uploaded_files(uploaded_keys)
        return await self._persist_failure(
            session,
            importacao_id,
            nome_arquivo,
            caminho_relativo,
            reason,
            item_id=item_id,
            status_item=status_item,
        )

    async def _persist_success(
        self,
        session: AsyncSession,
        importacao_id: int,
        origem_id: int | None,
        nome_arquivo: str,
        caminho_relativo: str | None,
        metadata: PesMetadata,
        design_key: str,
        preview_key: str,
        content_type: str | None,
        item_id: int | None = None,
    ) -> ItemImportado:
        desenho = Desenho(nome=metadata.nome_sugerido, imagem_preview_chave=preview_key)
        backup = ArquivoBackup(
            nome_original=nome_arquivo,
            nome_interno=Path(design_key).name,
            extensao=".pes",
            mime_type=content_type or "application/octet-stream",
            tamanho_bytes=metadata.tamanho_bytes,
            hash_sha256=metadata.hash_sha256,
            chave_storage=design_key,
        )
        matriz = Matriz(
            desenho=desenho,
            arquivo_backup=backup,
            origem_importacao_id=origem_id,
            caminho_relativo_origem=caminho_relativo,
            formato=metadata.formato,
            rotulo_tamanho=f"{metadata.largura_mm:.1f} x {metadata.altura_mm:.1f} mm",
            largura_mm=metadata.largura_mm,
            altura_mm=metadata.altura_mm,
            quantidade_cores=metadata.quantidade_cores,
            quantidade_pontos=metadata.quantidade_pontos,
        )
        if item_id is None:
            item = ItemImportacao(
                importacao_id=importacao_id,
                nome_arquivo=nome_arquivo,
                caminho_relativo=caminho_relativo,
            )
            session.add(item)
        else:
            item = await session.get(ItemImportacao, item_id)
            if item is None:
                raise ImportacaoArquivoError("Item de importação não encontrado.")
        item.matriz = matriz
        item.status = ItemImportacaoStatus.IMPORTADO
        item.motivo_falha = None
        item.processado_em = datetime.now(timezone.utc)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise

        return ItemImportado(
            id=item.id,
            nome_arquivo=item.nome_arquivo,
            caminho_relativo=item.caminho_relativo,
            status=item.status,
            matriz_id=matriz.id,
            motivo_falha=None,
            desenho_id=desenho.id,
            nome=desenho.nome,
            largura_mm=metadata.largura_mm,
            altura_mm=metadata.altura_mm,
            quantidade_pontos=metadata.quantidade_pontos,
            quantidade_cores=metadata.quantidade_cores,
        )

    async def _persist_failure(
        self,
        session: AsyncSession,
        importacao_id: int,
        nome_arquivo: str,
        caminho_relativo: str | None,
        reason: str,
        item_id: int | None = None,
        status_item: ItemImportacaoStatus = ItemImportacaoStatus.ERRO,
    ) -> ItemImportado:
        if item_id is None:
            item = ItemImportacao(
                importacao_id=importacao_id,
                nome_arquivo=nome_arquivo,
                caminho_relativo=caminho_relativo,
            )
            session.add(item)
        else:
            item = await session.get(ItemImportacao, item_id)
            if item is None:
                raise ImportacaoArquivoError("Item de importação não encontrado.")
        item.status = status_item
        item.motivo_falha = reason
        item.processado_em = datetime.now(timezone.utc)
        await session.commit()
        return self._to_item_importado(item)

    async def _atualizar_status_lote(
        self,
        session: AsyncSession,
        importacao_id: int,
    ) -> None:
        rows = (
            await session.execute(
                select(ItemImportacao.status, func.count(ItemImportacao.id))
                .where(ItemImportacao.importacao_id == importacao_id)
                .group_by(ItemImportacao.status)
            )
        ).all()
        counts = {status: count for status, count in rows}
        processados = sum(counts.get(status.value, 0) for status in TERMINAL_ITEM_STATUSES)
        importados = counts.get(ItemImportacaoStatus.IMPORTADO.value, 0)
        falhas = processados - importados

        importacao = await session.get(Importacao, importacao_id)
        if importacao is None:
            raise ImportacaoArquivoError("Importação não encontrada.")

        importacao.arquivos_importados = importados
        importacao.arquivos_com_falha = falhas
        if processados >= importacao.total_arquivos:
            importacao.status = (
                ImportacaoStatus.CONCLUIDO_COM_ERROS
                if falhas
                else ImportacaoStatus.CONCLUIDO
            )
            importacao.finalizado_em = datetime.now(timezone.utc)
        elif processados or counts.get(ItemImportacaoStatus.PROCESSANDO.value, 0):
            importacao.status = ImportacaoStatus.PROCESSANDO
            importacao.finalizado_em = None
        else:
            importacao.status = ImportacaoStatus.AGUARDANDO
            importacao.finalizado_em = None
        await session.commit()

    @staticmethod
    def _status_counts(
        itens: list[ItemImportado],
    ) -> dict[ItemImportacaoStatus, int]:
        counts = {status: 0 for status in TERMINAL_ITEM_STATUSES}
        for item in itens:
            try:
                status = ItemImportacaoStatus(item.status)
            except ValueError:
                continue
            if status in counts:
                counts[status] += 1
        return counts

    @staticmethod
    def _to_item_importado(item: ItemImportacao) -> ItemImportado:
        return ItemImportado(
            id=item.id,
            nome_arquivo=item.nome_arquivo,
            caminho_relativo=item.caminho_relativo,
            status=item.status,
            matriz_id=item.matriz_id,
            motivo_falha=item.motivo_falha,
        )

    async def _delete_uploaded_files(self, keys: list[str]) -> None:
        for key in keys:
            try:
                await asyncio.to_thread(self.storage.delete_object, key)
            except Exception:
                logger.exception("Não foi possível remover o arquivo temporário %s do MinIO", key)

    def _save_upload(self, source: BinaryIO, target_path: Path) -> None:
        source.seek(0)
        size = 0
        with target_path.open("wb") as target:
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > self.settings.max_upload_size_bytes:
                    raise ImportacaoArquivoError("O arquivo excede o tamanho máximo permitido.")
                target.write(chunk)

    @staticmethod
    def _validate_file_name(name: str) -> None:
        if Path(name).suffix.lower() != ".pes":
            raise ImportacaoArquivoError("Apenas arquivos .PES são aceitos.")

    @staticmethod
    def _validate_relative_paths(arquivos: list[UploadFile], caminhos_relativos: list[str] | None) -> None:
        if not arquivos:
            raise ImportacaoArquivoError("Envie pelo menos um arquivo .PES.")
        if caminhos_relativos is not None and len(caminhos_relativos) != len(arquivos):
            raise ImportacaoArquivoError("Envie um caminho relativo para cada arquivo selecionado.")

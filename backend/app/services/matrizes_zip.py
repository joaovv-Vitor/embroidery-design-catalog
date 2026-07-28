import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_STORED, ZipFile

from app.core.config import Settings, get_settings
from app.models import Matriz
from app.services.storage import ObjectStorage

INVALID_FILENAME_CHARACTERS = re.compile(r'[\x00-\x1f<>:"/\\|?*]')


def nome_arquivo_zip(nome_desenho: str) -> str:
    safe_name = INVALID_FILENAME_CHARACTERS.sub("_", nome_desenho).strip(" .")
    return f"{safe_name[:180] or 'matrizes'}.zip"


class MatrizesZipMuitoGrandeError(Exception):
    """The selected backups exceed the configured ZIP size limit."""


class MatrizesZipService:
    def __init__(
        self,
        settings: Settings | None = None,
        storage: ObjectStorage | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.storage = storage or ObjectStorage(self.settings)

    def criar(self, matrizes: list[Matriz]) -> Path:
        tamanho_total = sum(matriz.arquivo_backup.tamanho_bytes for matriz in matrizes)
        if tamanho_total > self.settings.max_zip_download_size_bytes:
            raise MatrizesZipMuitoGrandeError(
                "As matrizes selecionadas excedem o limite permitido para um único arquivo ZIP."
            )

        temporary = NamedTemporaryFile(
            prefix="matrizes-",
            suffix=".zip",
            delete=False,
        )
        zip_path = Path(temporary.name)
        temporary.close()

        try:
            self._escrever_zip(zip_path, matrizes)
        except Exception:
            zip_path.unlink(missing_ok=True)
            raise
        return zip_path

    def _escrever_zip(self, zip_path: Path, matrizes: list[Matriz]) -> None:
        used_names: set[str] = set()
        tamanho_escrito = 0
        with ZipFile(zip_path, mode="w", compression=ZIP_STORED, allowZip64=True) as archive:
            for matriz in matrizes:
                backup = matriz.arquivo_backup
                archive_name = self._unique_archive_name(
                    backup.nome_original,
                    used_names,
                )
                response = self.storage.get_object(backup.chave_storage)
                body = response["Body"]
                try:
                    with archive.open(archive_name, mode="w", force_zip64=True) as target:
                        while chunk := body.read(1024 * 1024):
                            tamanho_escrito += len(chunk)
                            if tamanho_escrito > self.settings.max_zip_download_size_bytes:
                                raise MatrizesZipMuitoGrandeError(
                                    "As matrizes selecionadas excedem o limite permitido "
                                    "para um único arquivo ZIP."
                                )
                            target.write(chunk)
                finally:
                    body.close()

    @staticmethod
    def _unique_archive_name(original_name: str, used_names: set[str]) -> str:
        basename = Path(original_name).name
        safe_name = INVALID_FILENAME_CHARACTERS.sub("_", basename).strip(" .")
        if not safe_name:
            safe_name = "matriz.pes"

        path = Path(safe_name)
        stem = path.stem[:180] or "matriz"
        suffix = path.suffix[:16] or ".pes"
        candidate = f"{stem}{suffix}"
        sequence = 2
        while candidate.casefold() in used_names:
            candidate = f"{stem} ({sequence}){suffix}"
            sequence += 1
        used_names.add(candidate.casefold())
        return candidate

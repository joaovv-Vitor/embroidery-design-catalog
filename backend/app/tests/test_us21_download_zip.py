from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from app.core.config import Settings
from app.main import app
from app.services.matrizes_zip import (
    MatrizesZipMuitoGrandeError,
    MatrizesZipService,
    nome_arquivo_zip,
)


class _Storage:
    def __init__(self, objects: dict[str, bytes]) -> None:
        self.objects = objects
        self.requested_keys: list[str] = []

    def get_object(self, key: str) -> dict[str, BytesIO]:
        self.requested_keys.append(key)
        return {"Body": BytesIO(self.objects[key])}


def _matriz(
    matriz_id: int,
    *,
    nome: str,
    chave: str,
    tamanho: int,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=matriz_id,
        arquivo_backup=SimpleNamespace(
            nome_original=nome,
            chave_storage=chave,
            tamanho_bytes=tamanho,
        ),
    )


def _settings(limite: int) -> Settings:
    return Settings(
        app_env="test",
        max_zip_download_size_bytes=limite,
    )


def test_zip_routes_are_documented() -> None:
    paths = app.openapi()["paths"]

    assert "post" in paths["/api/v1/desenhos/{desenho_id}/download-zip"]
    assert "get" in paths["/api/v1/matrizes/{matriz_id}/preview"]


def test_zip_streams_originals_and_sanitizes_duplicate_names() -> None:
    storage = _Storage(
        {
            "matrizes/a": b"primeira matriz",
            "matrizes/b": b"segunda matriz",
        }
    )
    service = MatrizesZipService(
        settings=_settings(1024),
        storage=storage,  # type: ignore[arg-type]
    )
    matrizes = [
        _matriz(
            1,
            nome="../Ursinha.PES",
            chave="matrizes/a",
            tamanho=15,
        ),
        _matriz(
            2,
            nome="ursinha.pes",
            chave="matrizes/b",
            tamanho=14,
        ),
    ]

    zip_path = service.criar(matrizes)  # type: ignore[arg-type]
    try:
        with ZipFile(zip_path) as archive:
            assert archive.namelist() == ["Ursinha.PES", "ursinha (2).pes"]
            assert archive.read("Ursinha.PES") == b"primeira matriz"
            assert archive.read("ursinha (2).pes") == b"segunda matriz"
        assert storage.requested_keys == ["matrizes/a", "matrizes/b"]
    finally:
        zip_path.unlink(missing_ok=True)


def test_zip_rejects_reported_total_before_accessing_storage() -> None:
    storage = _Storage({"matrizes/a": b"conteudo"})
    service = MatrizesZipService(
        settings=_settings(5),
        storage=storage,  # type: ignore[arg-type]
    )
    matriz = _matriz(
        1,
        nome="flor.pes",
        chave="matrizes/a",
        tamanho=8,
    )

    with pytest.raises(MatrizesZipMuitoGrandeError):
        service.criar([matriz])  # type: ignore[list-item]

    assert storage.requested_keys == []


def test_zip_removes_partial_file_when_stream_exceeds_reported_size(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = _Storage({"matrizes/a": b"conteudo maior"})
    service = MatrizesZipService(
        settings=_settings(5),
        storage=storage,  # type: ignore[arg-type]
    )
    matriz = _matriz(
        1,
        nome="flor.pes",
        chave="matrizes/a",
        tamanho=4,
    )
    temporary_path = tmp_path / "parcial.zip"

    class _Temporary:
        name = str(temporary_path)

        def close(self) -> None:
            return None

    monkeypatch.setattr(
        "app.services.matrizes_zip.NamedTemporaryFile",
        lambda **_kwargs: _Temporary(),
    )

    with pytest.raises(MatrizesZipMuitoGrandeError):
        service.criar([matriz])  # type: ignore[list-item]

    assert temporary_path.exists() is False


def test_zip_filename_is_safe() -> None:
    assert nome_arquivo_zip(' ../Ursinha: "floral" ') == '_Ursinha_ _floral_.zip'
    assert nome_arquivo_zip("...") == "matrizes.zip"

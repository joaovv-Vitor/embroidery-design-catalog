from decimal import Decimal
from types import SimpleNamespace

from app.api.routes.v1.desenhos import _detalhe_desenho
from app.main import app


def test_drawing_detail_routes_are_documented() -> None:
    openapi = app.openapi()
    schema = openapi["paths"]

    assert "get" in schema["/api/v1/desenhos/{desenho_id}"]
    assert "get" in schema["/api/v1/desenhos/{desenho_id}/preview"]
    assert "get" in schema["/api/v1/matrizes/{matriz_id}/download"]
    detalhe_properties = openapi["components"]["schemas"]["DesenhoDetalheResponse"]["properties"]
    assert "agrupado" in detalhe_properties
    assert "quantidade_variacoes" in detalhe_properties
    assert "tamanhos_disponiveis" in detalhe_properties


def test_drawing_detail_includes_variation_and_origin_metadata() -> None:
    origem = SimpleNamespace(identificacao="Pendrive Azul")
    matriz = SimpleNamespace(
        id=3,
        arquivo_backup=SimpleNamespace(nome_original="zebra-13cm.pes"),
        formato="PES",
        rotulo_tamanho="13 cm",
        largura_mm=Decimal("130.00"),
        altura_mm=Decimal("138.60"),
        quantidade_cores=8,
        quantidade_pontos=21393,
        origem_importacao=origem,
        caminho_relativo_origem="animais/zebra.pes",
    )
    categoria = SimpleNamespace(id=2, nome="Animais", cor="#22c55e", icone="paw-print")
    desenho = SimpleNamespace(
        id=1,
        nome="Zebra",
        categoria_id=2,
        favorito=True,
        descricao="Matriz de zebra",
        categoria=categoria,
        imagem_preview_chave="previews/zebra.png",
        matrizes=[matriz],
    )

    response = _detalhe_desenho(desenho)

    assert response.preview_url == "/api/v1/desenhos/1/preview"
    assert response.categoria.nome == "Animais"
    assert response.matrizes[0].origem_identificacao == "Pendrive Azul"
    assert response.matrizes[0].nome_arquivo == "zebra-13cm.pes"
    assert response.matrizes[0].download_url == "/api/v1/matrizes/3/download"
    assert response.agrupado is False
    assert response.quantidade_variacoes == 1
    assert response.tamanhos_disponiveis == ["13 cm"]


def test_grouped_drawing_detail_keeps_group_metadata_in_response() -> None:
    def original_drawing(
        desenho_id: int,
        matriz_id: int,
        tamanho: str,
    ) -> SimpleNamespace:
        matriz = SimpleNamespace(
            id=matriz_id,
            arquivo_backup=SimpleNamespace(nome_original=f"professora-{tamanho}.pes"),
            formato="PES",
            rotulo_tamanho=tamanho,
            largura_mm=Decimal("100.00"),
            altura_mm=Decimal("100.00"),
            quantidade_cores=6,
            quantidade_pontos=8000,
            origem_importacao=None,
            caminho_relativo_origem=f"professora/{tamanho}.pes",
        )
        return SimpleNamespace(
            id=desenho_id,
            nome=f"Professora {tamanho}",
            imagem_preview_chave=f"previews/{desenho_id}.png",
            matrizes=[matriz],
        )

    agrupamento = SimpleNamespace(
        id=10,
        nome="Gente que ama ensina",
        categoria_id=None,
        favorito=False,
        descricao=None,
        categoria=None,
        imagem_preview_chave="previews/agrupamento.png",
        eh_agrupamento=True,
        desenhos_agrupados=[
            original_drawing(1, 11, "8 cm"),
            original_drawing(2, 12, "10 cm"),
        ],
        matrizes=[],
    )

    payload = _detalhe_desenho(agrupamento).model_dump()

    assert payload["agrupado"] is True
    assert payload["quantidade_variacoes"] == 2
    assert payload["tamanhos_disponiveis"] == ["8 cm", "10 cm"]
    assert len(payload["matrizes"]) == 2

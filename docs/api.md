# API

O backend FastAPI expõe a documentação OpenAPI automaticamente. Em ambiente
local:

- Swagger UI: `http://localhost:8000/docs`;
- esquema OpenAPI: `http://localhost:8000/openapi.json`;
- health check: `GET http://localhost:8000/health`.

Com exceção de `/health`, as rotas da aplicação usam o prefixo `/api/v1`.

## Grupos de endpoints

| Grupo | Rotas principais | Responsabilidade |
|---|---|---|
| Catálogo | `GET /catalogo/desenhos` | Pesquisa, filtros, ordenação e paginação. |
| Categorias | `GET/POST /categorias`, `GET/PATCH/DELETE /categorias/{id}` | Gerenciamento das categorias. |
| Tags | `GET/POST /tags`, `GET/PATCH/DELETE /tags/{id}` | Gerenciamento dos termos complementares de organização. |
| Desenhos | `GET/PATCH/DELETE /desenhos/{id}` | Detalhes, edição de categoria/tags e envio à lixeira. |
| Favoritos | `PATCH /desenhos/{id}/favorito` | Favoritar ou desfavoritar. |
| Lixeira | `GET /desenhos/lixeira`, `POST /desenhos/{id}/restaurar`, `DELETE /desenhos/{id}/permanente` | Recuperação e exclusão definitiva. |
| Importações | `POST /importacoes/lotes`, `POST /importacoes/lotes/{id}/itens/{item_id}/arquivo`, `GET /importacoes/{id}` | Lotes retomáveis, arquivos e progresso. |
| Matrizes | `GET /matrizes/{id}/download`, `PATCH /matrizes/{id}` | Download original e edição da origem. |
| Vitrines públicas | `POST /vitrines`, `GET /vitrines/{token}` | Criação e visualização por token. |
| Gestão de vitrines | `GET /vitrines`, `PATCH /vitrines/{id}/status`, `DELETE /vitrines/{id}` | Listagem, desativação e exclusão. |

Use o Swagger para consultar schemas, campos obrigatórios, respostas e códigos de
erro atualizados.

## Catálogo paginado

Exemplo:

```http
GET /api/v1/catalogo/desenhos?pagina=1&por_pagina=12&busca=flor&categoria_id=2&tag_id=5&somente_favoritos=false&ordenar_por=criado_em&ordem=desc
```

Parâmetros suportados:

- `pagina`: começa em 1;
- `por_pagina`: padrão 12, máximo 50;
- `busca`: nome do desenho ou categoria, até 120 caracteres;
- `categoria_id`: categoria principal;
- `tag_id`: uma tag vinculada ao desenho;
- `somente_favoritos`: filtro booleano;
- `ordenar_por`: `nome`, `criado_em` ou `atualizado_em`;
- `ordem`: `asc` ou `desc`.

A resposta contém `itens`, `total`, `pagina`, `por_pagina`, `total_paginas` e
`tem_mais`. A ordenação usa o ID como desempate para manter a paginação
determinística.

Os itens do catálogo e os detalhes retornam as tags vinculadas com `id` e
`nome`. Busca, categoria, tag e favoritos podem ser combinados, e o filtro
continua sendo aplicado pelo backend durante a paginação.

```bash
curl "http://localhost:8000/api/v1/catalogo/desenhos?pagina=1&por_pagina=12"
```

## Tags e vínculos

Os nomes das tags são obrigatórios e únicos após normalização de maiúsculas,
minúsculas e espaços. Renomear uma tag preserva seus vínculos; a exclusão retorna
conflito enquanto houver algum desenho associado.

`PATCH /api/v1/desenhos/{id}` aceita `tag_ids`:

```json
{
  "tag_ids": [2, 5, 9]
}
```

O campo omitido preserva as tags existentes. Uma lista vazia remove todos os
vínculos do desenho sem excluir as tags do sistema.

## Importação em lote

O fluxo confiável cria primeiro um lote persistente:

```http
POST /api/v1/importacoes/lotes
Content-Type: application/json
```

```json
{
  "nome_lote": "Acervo antigo",
  "identificacao_origem": "Pendrive azul",
  "arquivos": [
    {"nome_arquivo": "flor.pes", "caminho_relativo": "flores/flor.pes"},
    {"nome_arquivo": "gato.pes", "caminho_relativo": "animais/gato.pes"}
  ]
}
```

A resposta contém o ID do lote e o ID de cada item. Cada arquivo é enviado
isoladamente por `multipart/form-data`:

```http
POST /api/v1/importacoes/lotes/{id}/itens/{item_id}/arquivo
```

O frontend limita a três uploads simultâneos. Os estados do lote são
`aguardando`, `processando`, `concluido` e `concluido_com_erros`; cada item
termina como `importado`, `duplicado`, `invalido` ou `erro`.

O progresso e o resultado completo são consultados em
`GET /api/v1/importacoes/{id}`. O ID ativo fica salvo no cliente para que um
reload ou timeout retome o acompanhamento. Se um reload impedir o envio de
arquivos que ainda estavam apenas na fila do navegador, a interface permite
encerrá-los explicitamente como erro por
`POST /api/v1/importacoes/lotes/{id}/finalizar-pendentes`. O endpoint legado
`POST /api/v1/importacoes/lote` continua disponível temporariamente para
compatibilidade.

## Previews e downloads

- `GET /api/v1/desenhos/{id}/preview` entrega o preview ativo com `ETag` e
  `Cache-Control`;
- `GET /api/v1/desenhos/lixeira/{id}/preview` entrega o preview da lixeira;
- `GET /api/v1/matrizes/{id}/download` transmite o `.PES` original e envia
  `Content-Disposition` com o nome preservado;
- previews públicos de vitrines usam tokens e não expõem o arquivo `.PES`.

Um desenho sem preview continua aparecendo no catálogo. A ausência de backup no
download retorna uma mensagem de erro própria sem derrubar a aplicação.

## Vitrines públicas

Uma vitrine é criada com pelo menos um desenho. O backend gera token aleatório,
validade de sete dias e snapshots de nome/preview. Apenas vitrines ativas e não
expiradas podem ser consultadas publicamente.

`GET /api/v1/vitrines/{token}/compartilhar` gera a página intermediária com
metadados Open Graph e redirecionamento para o site. `API_PUBLIC_URL` e
`FRONTEND_PUBLIC_URL` precisam corresponder ao ambiente publicado.

## Autenticação

Não há autenticação implementada. As rotas administrativas foram concebidas para
um ambiente privado de uma única usuária. CORS não é autenticação; restrinja a
exposição da API por rede, proxy ou outra camada apropriada ao ambiente.

## Documentação relacionada

- [Desenvolvimento](development.md)
- [Banco e armazenamento](database.md)
- [Segurança](security.md)
- [Testes](testing.md)

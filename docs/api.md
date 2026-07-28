# API

O backend FastAPI expõe a documentação OpenAPI automaticamente. Em ambiente
local:

- Swagger UI: `http://localhost:8000/docs`;
- esquema OpenAPI: `http://localhost:8000/openapi.json`;
- health check: `GET http://localhost:8000/health`.
- readiness do banco: `GET http://localhost:8000/ready`.

Com exceção de `/health`, as rotas da aplicação usam o prefixo `/api/v1`.

## Grupos de endpoints

| Grupo | Rotas principais | Responsabilidade |
|---|---|---|
| Autenticação | `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me`, `POST /auth/logout` | Login, renovação, consulta e revogação da sessão administrativa. |
| Catálogo | `GET /catalogo/desenhos` | Pesquisa, filtros, ordenação e paginação. |
| Categorias | `GET/POST /categorias`, `GET/PATCH/DELETE /categorias/{id}` | Gerenciamento das categorias. |
| Desenhos | `GET/PATCH/DELETE /desenhos/{id}` | Detalhes, edição de categoria e envio à lixeira. |
| Agrupamentos | `POST /desenhos/agrupar/preparar`, `POST /desenhos/agrupar`, `POST /desenhos/{id}/desagrupar` | Confirmação, criação e reversão de grupos de tamanhos. |
| Classificação em lote | `PATCH /desenhos/categoria-em-lote` | Aplica uma categoria a até 500 desenhos selecionados. |
| Favoritos | `PATCH /desenhos/{id}/favorito` | Favoritar ou desfavoritar. |
| Lixeira | `GET /desenhos/lixeira`, `POST /desenhos/{id}/restaurar`, `DELETE /desenhos/{id}/permanente` | Recuperação e exclusão definitiva. |
| Importações | `POST /importacoes/lotes`, `POST /importacoes/lotes/{id}/itens/{item_id}/arquivo`, `GET /importacoes/{id}` | Lotes retomáveis, arquivos e progresso. |
| Matrizes | `GET /matrizes/{id}/preview`, `GET /matrizes/{id}/download`, `POST /desenhos/{id}/download-zip`, `PATCH /matrizes/{id}` | Preview, download individual/ZIP e edição da origem. |
| Vitrines públicas | `POST /vitrines`, `GET /vitrines/{token}` | Criação e visualização por token. |
| Gestão de vitrines | `GET /vitrines`, `PATCH /vitrines/{id}/status`, `DELETE /vitrines/{id}` | Listagem, desativação e exclusão. |

Use o Swagger para consultar schemas, campos obrigatórios, respostas e códigos de
erro atualizados.

## Catálogo paginado

Exemplo:

```http
GET /api/v1/catalogo/desenhos?pagina=1&por_pagina=12&busca=flor&sem_categoria=true&somente_favoritos=false&ordenar_por=criado_em&ordem=desc
```

Parâmetros suportados:

- `pagina`: começa em 1;
- `por_pagina`: padrão 12, máximo 50;
- `busca`: nome do desenho ou categoria, até 120 caracteres;
- `categoria_id`: categoria principal;
- `sem_categoria`: quando verdadeiro, retorna somente desenhos sem categoria e
  tem precedência sobre `categoria_id`;
- `somente_favoritos`: filtro booleano;
- `ordenar_por`: `nome`, `criado_em` ou `atualizado_em`;
- `ordem`: `asc` ou `desc`.

A resposta contém `itens`, `total`, `pagina`, `por_pagina`, `total_paginas` e
`tem_mais`. A ordenação usa o ID como desempate para manter a paginação
determinística.

Busca, categoria e favoritos podem ser combinados, e os filtros continuam
sendo aplicados pelo backend durante a paginação.

```bash
curl "http://localhost:8000/api/v1/catalogo/desenhos?pagina=1&por_pagina=12"
```

## Classificação em lote

`PATCH /api/v1/desenhos/categoria-em-lote` recebe IDs únicos e uma categoria:

```json
{
  "desenho_ids": [12, 18, 25],
  "categoria_id": 4
}
```

A categoria deve existir e podem ser enviados de 1 a 500 desenhos. Os desenhos
ativos são atualizados na mesma transação. A resposta informa `atualizados`,
`desenho_ids_atualizados` e uma falha individual para cada desenho inexistente
ou que já esteja na lixeira.

## Agrupamento de tamanhos

O agrupamento é sempre iniciado pela administradora e não tenta inferir
automaticamente arquivos semelhantes. A preparação recebe os desenhos
selecionados e retorna nome do arquivo, preview, dimensões, pontos e cores:

```http
POST /api/v1/desenhos/agrupar/preparar
```

```json
{
  "desenho_ids": [12, 18, 25]
}
```

Após a confirmação, o agrupamento recebe os IDs únicos das matrizes e o nome do
novo card:

```http
POST /api/v1/desenhos/agrupar
```

```json
{
  "matriz_ids": [30, 41, 57],
  "nome": "Ursinha floral"
}
```

Os desenhos e arquivos originais não são modificados. Eles ficam vinculados a
um desenho agrupador e deixam de aparecer como cards independentes. Para
restaurá-los, use `POST /api/v1/desenhos/{id}/desagrupar`.

O ZIP aceita de uma a 100 matrizes que pertençam ao desenho informado:

```http
POST /api/v1/desenhos/{id}/download-zip
Content-Type: application/json
```

```json
{
  "matriz_ids": [30, 41, 57]
}
```

O backend valida os IDs, nomes internos e o limite
`MAX_ZIP_DOWNLOAD_SIZE_BYTES`. A montagem ocorre fora do event loop, em arquivo
temporário removido ao terminar a resposta. Exceder o limite retorna `413`.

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
- `GET /api/v1/matrizes/{id}/preview` entrega o preview da variação original;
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

Todas as rotas administrativas exigem uma sessão válida. A web usa cookie
`HttpOnly`; o desktop recebe um token Bearer somente quando solicita sessão
persistente. O backend armazena apenas o SHA-256 do token e permite renovação e
revogação.

As rotas públicas de vitrine permanecem acessíveis por seu token próprio. CORS
continua não sendo autenticação e deve autorizar somente as interfaces conhecidas.

Em ambientes diferentes de `development` e `test`, o backend não aceita iniciar
sem `ADMIN_PASSWORD_HASH`. Gere o hash Argon2 com:

```bash
cd backend
python scripts/generate_admin_password_hash.py
```

`GET /health` verifica somente o processo. `GET /ready` também consulta o
PostgreSQL e retorna `503` enquanto o banco estiver indisponível ou a revisão do
Alembic não corresponder ao `head` do código.

## Documentação relacionada

- [Desenvolvimento](development.md)
- [Banco e armazenamento](database.md)
- [Segurança](security.md)
- [Testes](testing.md)

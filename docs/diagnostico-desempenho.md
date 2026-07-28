# Diagnóstico de desempenho

## Objetivo

O backend registra o tempo gasto dentro da aplicação para separar atrasos do
FastAPI de atrasos anteriores, como Cloudflare, firewall, Traefik e rede Docker.

Configure no ambiente:

```env
APP_VERSION=commit-ou-identificador-do-deploy
REQUEST_DIAGNOSTICS_ENABLED=true
```

`APP_VERSION` deve identificar exatamente o código implantado. Use o SHA do
commit quando o processo de deploy disponibilizá-lo.

## Cabeçalhos de diagnóstico

Com o diagnóstico habilitado, toda resposta gerada pela aplicação inclui:

| Cabeçalho | Conteúdo |
| --- | --- |
| `X-Request-ID` | Identificador aleatório para correlacionar resposta e logs. |
| `X-Process-Time` | Segundos até o início da resposta dentro da aplicação. |
| `Server-Timing` | Mesmo tempo, em milissegundos, visível no navegador. |

O tempo total observado pelo cliente inclui rede e proxies. Uma diferença grande
entre o tempo total e `X-Process-Time` indica que a espera ocorreu antes de a
requisição chegar ao FastAPI ou depois de a resposta sair dele.

Exemplo:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  --dump-header - \
  https://api-matrizes.joojserver.com.br/health
```

## Logs do backend

O backend emite dois eventos JSON por requisição:

```text
{"event":"http_request_started","request_id":"...","method":"GET","path":"/health","cf_ray":"..."}
{"event":"http_request_finished","request_id":"...","method":"GET","path":"/health","status":200,"response_start_ms":0.3,"duration_ms":0.5,"cf_ray":"..."}
```

Query strings e corpos não são registrados. `cf_ray` permite correlacionar o
evento com a requisição observada pela Cloudflare.

Interpretação:

| Resultado | Área provável |
| --- | --- |
| Cliente lento e `X-Process-Time` baixo | Cloudflare, tunnel, firewall, Traefik ou rede até a origem. |
| Cliente e `X-Process-Time` altos | Processo FastAPI, event loop ou dependência chamada pela rota. |
| Log de início aparece somente após a espera | Atraso anterior ao FastAPI. |
| Log de início aparece imediatamente e o fim demora | Atraso dentro da aplicação. |

## Traefik e Dokploy

Ative temporariamente o access log do Traefik e registre, quando disponíveis,
`Duration`, `OriginDuration`, `Overhead`, status, host e `CF-Ray`. Evite registrar
headers de autorização, cookies e query strings.

Compare três caminhos durante o mesmo pico:

1. `http://127.0.0.1:8000/health` dentro do container backend;
2. `http://<backend>:8000/health` a partir da rede/container do Traefik;
3. `https://api-matrizes.joojserver.com.br/health` externamente.

Não use testes de carga em produção. Para reproduzir a Home, limite-se aos três
GETs normais e a poucas repetições.

## Healthcheck

O Compose verifica `/health` a cada 30 segundos. Essa rota é um teste de
liveness: ela confirma que o processo responde, mas não consulta PostgreSQL nem
MinIO. O corpo também informa `environment` e `version` para identificar o
deploy.

Após concluir o diagnóstico, `REQUEST_DIAGNOSTICS_ENABLED=false` desativa os
cabeçalhos e os dois logs por requisição sem remover o middleware.

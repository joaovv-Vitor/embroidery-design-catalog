# Testes e validação

## Verificações JavaScript

Na raiz do repositório:

```bash
npm test
npm run typecheck
npm run check
```

`npm run check` executa typecheck dos workspaces, testes do pacote compartilhado e
builds Vite do site e do desktop. Ele não compila a camada Rust nem executa os
testes Python.

## Backend

Com o ambiente virtual ativo:

```bash
cd backend
pytest
ruff check app
```

Para validar integrações reais com o `.env` configurado:

```bash
python scripts/test_connections.py
```

O script de conexões modifica apenas um objeto temporário no bucket e o remove ao
final. Execute-o somente em um ambiente autorizado.

## Tauri/Rust

Em ambiente com Rust e dependências do Tauri:

```bash
cd app/src-tauri
cargo test
cargo clippy -- -D warnings
```

Os comportamentos específicos de unidades removíveis devem ser testados em um
Windows com um dispositivo apropriado conectado.

## Checklist manual

### Autenticação

- [ ] Sem sessão, rotas administrativas respondem `401`.
- [ ] Login inválido não cria sessão e apresenta mensagem genérica.
- [ ] Login válido libera catálogo, importação, categorias e lixeira.
- [ ] Logout revoga a sessão e volta para a tela de login.
- [ ] A vitrine pública continua abrindo sem login enquanto válida.
- [ ] Fechar e reabrir o desktop restaura e renova a sessão persistente.
- [ ] Após logout no desktop, reabrir o aplicativo exige novo login.
- [ ] Previews administrativos aparecem no desktop autenticado.
- [ ] O banco guarda somente o hash do token, nunca o token ou a senha.

### Catálogo e organização

- [ ] A primeira consulta carrega no máximo 12 desenhos em telas maiores e 8 em telas menores.
- [ ] Pesquisa, categoria, favoritos e ordenação retornam resultados corretos.
- [ ] Categoria e favoritos podem ser combinados na mesma consulta.
- [ ] **Sem categoria** lista somente matrizes pendentes e funciona junto com a busca.
- [ ] Ao categorizar uma matriz filtrada, ela deixa a lista sem recarregar os demais cards.
- [ ] Quando não houver pendências, a interface informa que todas as matrizes foram categorizadas.
- [ ] O modo de seleção permite marcar e desmarcar vários cards.
- [ ] Aplicar categoria em massa exige confirmação com nome e quantidade.
- [ ] Somente os cards atualizados mudam ou deixam o filtro atual.
- [ ] Falhas parciais identificam a matriz e não desfazem as demais atualizações.
- [ ] Cancelar a seleção não altera nenhuma matriz.
- [ ] **Carregar mais desenhos** não duplica cards.
- [ ] Previews são carregados progressivamente e falhas exibem fallback.
- [ ] Detalhes, edição, favorito e download funcionam.
- [ ] O nome original do `.PES` é preservado no download.
- [ ] Selecionar duas ou mais matrizes abre a confirmação com preview e dados técnicos.
- [ ] Confirmar o agrupamento substitui os cards originais por um card com tamanhos disponíveis.
- [ ] Os detalhes do grupo preservam cada matriz como uma variação independente.
- [ ] É possível baixar uma variação individual, algumas ou todas em um ZIP válido.
- [ ] Desfazer o agrupamento restaura os cards, categorias e arquivos originais.
- [ ] Matrizes que não pertencem ao grupo não podem ser incluídas no ZIP.

### Importação

- [ ] Um `.PES` válido gera desenho, matriz, backup e preview.
- [ ] Extensão inválida apresenta mensagem compreensível.
- [ ] Um lote continua após falha individual.
- [ ] Uma seleção com 100 ou mais arquivos não depende de uma única requisição longa.
- [ ] Nunca existem mais de três uploads de arquivos ativos simultaneamente.
- [ ] O progresso apresenta “processados de total” usando dados persistidos do backend.
- [ ] Recarregar a página retoma a consulta do lote ativo pelo identificador salvo.
- [ ] Após reload, uploads que não chegaram ao servidor podem ser encerrados com erro explícito.
- [ ] Timeout de um upload consulta o item antes de tentar novamente ou informar erro.
- [ ] O relatório separa importados, duplicados, inválidos e erros com seus motivos.
- [ ] Repetir arquivos já importados produz status duplicado sem criar novos desenhos.
- [ ] Origem e caminho relativo aparecem nos detalhes quando informados.

### Categorias e lixeira

- [ ] É possível criar, editar e listar categorias.
- [ ] Categoria vinculada não pode ser excluída.
- [ ] Remoção exige confirmação e envia o desenho à lixeira.
- [ ] A lixeira mostra preview, restaura dentro do prazo e exclui definitivamente.

### Vitrines

- [ ] Não é possível criar vitrine sem desenhos.
- [ ] Link público abre sem login enquanto ativo e dentro da validade.
- [ ] Página pública não expõe download, origem, hash, pontos ou cores.
- [ ] Copiar link e compartilhar no WhatsApp usam o domínio correto.
- [ ] Desativação interrompe o acesso e exclusão não remove desenhos.

### Aplicativo Windows

- [ ] Seletor nativo encontra `.pes` e `.PES` recursivamente.
- [ ] Pasta vazia e entradas ilegíveis apresentam estados claros.
- [ ] Nenhum caminho absoluto aparece no catálogo ou em vitrines.
- [ ] **Enviar para máquina** aparece apenas no desktop.
- [ ] Lista de unidades mostra letra, volume e espaço livre.
- [ ] Caminhos absolutos e `..` são rejeitados.
- [ ] Cancelar, substituir e salvar cópia funcionam em conflitos.
- [ ] Remoção da unidade durante a escrita produz erro compreensível.
- [ ] Arquivos temporários não permanecem após falha.

## Homologação antes de produção

- [ ] Migrations aplicadas em uma cópia/ambiente de homologação.
- [ ] `alembic current` termina em `(head)` e `GET /ready` responde `200`.
- [ ] `ADMIN_PASSWORD_HASH` está configurado fora de variáveis `VITE_*`.
- [ ] Backend e frontend usam URLs do mesmo ambiente.
- [ ] CORS autoriza somente as origens necessárias.
- [ ] Fluxo completo de importação e download validado.
- [ ] Vitrine pública validada em celular ou viewport equivalente.
- [ ] Logs não exibem segredos nem caminhos locais sensíveis.
- [ ] Backup e procedimento de rollback foram confirmados.

## Documentação relacionada

- [Desenvolvimento](development.md)
- [Deploy](deployment.md)
- [Diagnóstico de desempenho](diagnostico-desempenho.md)
- [Aplicativo desktop](desktop.md)
- [Segurança](security.md)

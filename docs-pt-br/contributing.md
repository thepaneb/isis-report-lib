# Contribuindo

O isis-report-lib é uma biblioteca pequena, mantida por uma pessoa. Relatos de
bug, pull requests focados e correções de documentação são bem-vindos.

## Obtendo o software

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium   # necessário para gerar PDFs
```

As saídas HTML, CSV e texto não precisam do Playwright; para elas instale o
pacote base. O XLSX usa o extra `[xlsx]` e também não precisa de navegador.

O guia do usuário completo, a referência da API e os exemplos estão no
[guia do usuário](guide.md) e no [README do projeto](https://github.com/thepaneb/isis-report-lib#readme).

## Relatar um bug ou pedir um recurso

Abra uma issue em <https://github.com/thepaneb/isis-report-lib/issues>. Inclua:

- a versão da biblioteca (`pip show isis-report-lib`) e os extras em uso;
- o formato de saída (`pdf` / `xlsx` / `csv` / `html`);
- um payload mínimo que reproduza o problema (com dados reais ofuscados) e o
  comportamento observado versus o esperado.

Para **vulnerabilidades de segurança**, não abra uma issue pública: use o fluxo
privado de
[GitHub Security Advisory](https://github.com/thepaneb/isis-report-lib/security/advisories/new)
descrito em [`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

## Contribuir com código ou documentação

Pull requests contra a `main` são o mecanismo de contribuição:

1. Faça um fork do repositório e crie um branch (`feat/...`, `fix/...`, `docs/...`).
2. Adicione ou atualize testes para mudanças de comportamento.
3. Rode as verificações abaixo.
4. Abra um pull request; o CI precisa ficar verde e o mantenedor revisa antes
   do squash merge.

> **PRs de fork e code scanning:** PRs de fork que só mexem em docs/config são
> tratados automaticamente. PRs de fork que mudam código, testes, CI ou
> dependências são intencionalmente bloqueados pela regra de code scanning (o
> SARIF gerado pelo fork não é confiável); o mantenedor integra esses casos a
> partir de um branch no próprio repositório. Abra uma issue antes para
> qualquer coisa além de docs/config.

## Depreciações

Superfícies públicas são depreciadas por pelo menos um minor antes da remoção,
com um aviso, uma entrada `### Deprecated` no CHANGELOG e um alvo de remoção.
Correções de segurança podem pular a janela. A política completa está na
[política de suporte](support.md).

## Contribuições assistidas por IA

Ferramentas de IA são permitidas. Declare a ferramenta/modelo e o escopo no pull
request, revise e teste a saída, e mantenha a autoria final humana. Nunca cole
tokens, `.env.local`, chaves privadas, dados de clientes ou URLs privadas em um
prompt. Mudanças assistidas por IA passam pelos mesmos gates de CI e revisão.
Veja [`AI_USAGE.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AI_USAGE.md)
e as regras de conteúdo não confiável em
[`AGENTS.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AGENTS.md).

## Revisões locais advisory (Jev)

O repositório traz uma revisão de diff local e advisory em `scripts/`:

```bash
python scripts/jev_review.py --diff-file pr.diff --auto-packs --lang en
python scripts/jev_review.py --diff-file pr.diff --profile strict
python scripts/jev_review.py --list-packs
python scripts/jev_review.py --self-test
```

- `--auto-packs` seleciona `core` mais os packs implicados pelos caminhos
  alterados (`quality`, `docs`, `security`, `release`).
- O modelo padrão é `jev-1.13-free`, com uma cadeia de fallback paga.
- A chave vem de `OPENCODE_API_KEY` ou `--env-file`; nunca a commite.
- Os relatórios vão para `.jev/` (gitignored).

O workflow **Jev review (advisory)** do CI roda em PRs do mesmo repositório e
por dispatch manual. Ele sobe `.jev/jev-review.md|json` como artefato e resumo do
job, e publica um comentário sticky compacto apenas quando há achados ou um
veredito `comment`/`block`. Não é um check obrigatório e não substitui testes,
lint, mypy ou revisão humana. O diff filtrado é enviado ao OpenCode Console;
veja a nota de egresso de dados no `AGENTS.md`.

Mantenedores de release também podem rodar o preflight de estado do repo:

```bash
python scripts/release_preflight.py --version 1.0.0
python scripts/release_preflight.py --version 1.0.0 --remote
```

`--remote` verifica PyPI, os assets do GitHub Release, docs/security.txt e o
GHCR. Para calibrar depois de mudar o modelo ou o threshold, use o harness
local:

```bash
python scripts/jev_calibrate.py --config calibration/jev-cases.json --dry-run
python scripts/jev_calibrate.py --config calibration/jev-cases.json
```

Veja [`calibration/README.md`](https://github.com/thepaneb/isis-report-lib/blob/main/calibration/README.md)
para a configuração do corpus.

## Integrando PRs de fork (mantenedores)

Para um PR de fork com código/testes/CI/dependências, crie um branch
`integrate/pr-<N>` neste repositório a partir da `main`, aplique os commits do
contribuidor e preserve o autor original:

- use `git cherry-pick` quando os commits estiverem limpos, ou
  `git commit --author=...` ao aplicar o diff/conflitos; use `Co-authored-by`
  para autores adicionais;
- abra um PR interno dizendo `Supersedes #<N>` e `Original author: @<user>`;
- merge com **Rebase and merge**, nunca squash (o squash substituiria o autor
  pelo mantenedor);
- feche o PR original com um link e o crédito.

A sequência completa de comandos e o checklist estão no
[`CONTRIBUTING.md`](https://github.com/thepaneb/isis-report-lib/blob/main/CONTRIBUTING.md#maintainer-integrating-a-fork-pr).
Nunca use `--admin` para burlar o gate de code scanning.

```bash
pip install -e ".[dev]"
python -m pytest tests -q -m "not browser"
python -m ruff check src tests demo fuzz
python -m ruff format --check src tests demo fuzz
python -m mypy src
```

Veja [`CONTRIBUTING.md`](https://github.com/thepaneb/isis-report-lib/blob/main/CONTRIBUTING.md)
para o checklist completo (suíte inteira, gate de cobertura, fuzzing e builds
de docs). Os padrões de código e o modelo de segurança/confiança são vinculantes em
[`STANDARDS.md`](https://thepaneb.github.io/isis-report-lib/STANDARDS/); o layout e as armadilhas estão no
[`AGENTS.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AGENTS.md).

Ao enviar uma contribuição, você concorda que ela é licenciada sob a licença MIT
do projeto.

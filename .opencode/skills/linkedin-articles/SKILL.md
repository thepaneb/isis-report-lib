---
name: linkedin-articles
description: Create, update and publish the local LinkedIn native articles (linkedin/articles) for this library, in pt-BR and English, keeping the two languages in sync and tracking local changes against what was drafted or published. Use when asked to "criar artigo", "expandir artigo", "publicar artigo", "atualizar tradução", "sincronizar artigo" or "post longo".
compatibility: opencode
---

# LinkedIn Articles

`linkedin/articles/` guarda os **artigos nativos** (long-form). É **local
(gitignored)** — nunca commitar. A API de Posts **não** cria artigo nativo:
publicar é manual, pelo editor do LinkedIn, e exige aprovação explícita.

## Estrutura por artigo

```
linkedin/articles/NN-slug/
├── artigo-pt-linkedin.md          ← fonte (título, dek, gancho, seções)
├── artigo-en-linkedin.md          ← tradução, mesma estrutura
├── artigo-{pt,en}-linkedin.html   ← corpo para colar (referência)
├── artigo-{pt,en}-linkedin-paste.html     ← marcadores de imagem
├── artigo-{pt,en}-linkedin-plain-page.html ← corpo sem imagens, para colar
├── artigo-{pt,en}-linkedin.txt    ← fallback texto puro
├── publicacao.md · README.md      ← metadados e índice do pacote
├── visuals.json / visuals-en.json ← capa + diagramas por idioma
├── assets/ · assets-en/           ← PNGs por idioma
└── exemplo/                       ← payloads/.toon/CSV usados no texto
```

## Ferramentas

```sh
python linkedin/articles/gen_article_visuals.py NN-slug [--lang en] [--only capa]
python linkedin/articles/build_linkedin_html.py NN-slug [--lang en]
python linkedin/articles/make_article_notes.py NN-slug [--force]
python linkedin/articles/check_articles.py [--warn]
```

- `gen_article_visuals.py` lê `visuals.json` (pt) ou `visuals-en.json` (en) e
  escreve `assets/` ou `assets-en/`. Tipos: `steps` e `cards`.
- `build_linkedin_html.py` gera HTML, `paste`, `plain-page`, txt e prévia.
- `make_article_notes.py` deriva `publicacao.md`/`README.md` do md + visuals.
- `check_articles.py` compara hash da fonte (md + visuals + imagens) com o
  estado e verifica a sincronia PT→EN.

## Formatação do editor (obrigatória)

- **sem headings**: seção = parágrafo em **negrito com emoji** (`**3. 🏗️ …**`);
- divisores `---` entre seções;
- blockquote **só com um parágrafo**;
- código sempre **fora** de listas/blockquotes;
- **sem tabela** (a paleta não tem): comparativo vira imagem + bullets;
- legendas em itálico viram **legenda do bloco de imagem**, nunca parágrafo;
- **CTA**: cada link (`🌐`, `💻`, `📦`) em **parágrafo próprio** — no `.md`,
  separe com linha em branco; uma quebra simples vira um parágrafo só no paste.

## Workflow — criar/expandir

1. Leia `linkedin/articles/README.md` (roadmap e regras) e o pacote vizinho.
2. Derive fatos do repo: `README.md`, `docs/guide.md`, `CHANGELOG.md`,
   `docs/ROADMAP.md` e o código citado. Nunca invente número.
3. Escreva **pt** primeiro (`artigo-pt-linkedin.md`), com 8–11 seções,
   gancho, “Em 30 segundos”, bullets, e uma seção **Limites honestos**.
4. Traduza para `artigo-en-linkedin.md` (mesma estrutura e NN).
5. `visuals.json` + `visuals-en.json` (capa + 2–3 diagramas).
6. Rode visuals e build nos dois idiomas.
7. `make_article_notes.py` e atualize a tabela de pacotes no README.
8. `check_articles.py --mark NN-slug --lang en --status local` (grava o hash
   do PT em `enSyncedFrom`).

## Workflow — publicar (manual, pelo navegador do usuário)

Só com **pedido explícito**. Pare no **rascunho** e peça aprovação antes de
clicar em Publicar.

1. `python -m http.server <porta> --directory linkedin/articles/NN-slug`
2. Abra `artigo-<lang>-linkedin-plain-page.html`, copie o conteúdo.
3. No editor (`linkedin.com/article/new`), preencha título e cole o corpo
   (clique no corpo antes de colar; se falhar, digite um caractere e desfaça).
4. Suba a capa (`assets[-en]/capa.png`) e preencha **crédito/legenda** da capa.
5. Para cada imagem: apague a legenda-parágrafo, insira a figura pelo botão de
   imagem (2–4 passos por imagem), defina **alt** e, depois, mova a legenda para
   o campo de legenda do bloco.
6. Confira: `figure` count, legendas preenchidas, nenhuma legenda no corpo,
   rascunho salvo.
7. Registre: `check_articles.py --mark NN-slug --lang <lang> --status draft
   --url <url do rascunho>`; ao publicar, `--status published`.

## Controle de drift

- `--mark` grava status (`local`/`draft`/`published`), URL e hash.
- Fonte mudou depois do mark → `ALTERADO` (atualize no LinkedIn e remaque).
- PT mudou depois da tradução → `EN DESATUALIZADO` (atualize `artigo-en` e
  `visuals-en`, rode o build e remaque o `en`).
- Artigos `local` não geram alerta de hash, só de sincronia.

## Regras

- **Fatos do repo**, com versão/testes/cobertura atuais.
- Toda seção de destaque precisa de **limite honesto** correspondente.
- **pt é a fonte**; en espelho com a mesma estrutura.
- Capa 1200×644 com crédito (`Arte: …`); nunca repetir a capa no corpo.
- Publicar, apagar e mudar configurações exigem aprovação.

## Verificação (obrigatória)

- [ ] pt e en com a mesma estrutura; números atuais
- [ ] build dos dois idiomas, imagens referenciadas existem
- [ ] legendas no bloco de imagem (nenhuma sobrando no corpo)
- [ ] capa com crédito
- [ ] `check_articles.py` sem divergência
- [ ] estado atualizado (`--mark`) após rascunho/publicação

## Armadilhas

- `docs/` é o site Zensical (`--strict`): artigo **não** vai para lá.
- Colar imagem como data URI cria placeholder quebrado — use o botão de imagem.
- Apagar blocos por seleção de intervalo pode levar a figura junto: selecione só
  o parágrafo e limpe o texto.
- O editor autossalva; o indicador “Rascunho – salvo” é a fonte de verdade.
- `linkedin/articles/` e `state.json` são locais: não versionar.

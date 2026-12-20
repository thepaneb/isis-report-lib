# Guia do usuário

Passo a passo orientado a tarefas para o dia a dia com o isis-report-lib. O
[README](https://github.com/thepaneb/isis-report-lib#readme) continua sendo a
referência exaustiva (todas as tabelas de parâmetros ficam lá); este guia mostra
como as peças se encaixam.

## Primeiro relatório

Instale o extra de PDF e uma build do Chromium:

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium
```

Um relatório é um dict de payload: `meta` (título e afins), um `layout`
opcional (colunas) e `data` (registros):

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Sales Order", "locale": "en-US"},
    "layout": {
        "product": {"label": "Product", "format_mask": "str", "alignment": "left"},
        "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
    },
    "data": [{"product": "Pen", "total": 5.50}, {"product": "Ink", "total": 12.00}],
}

pdf_bytes = generate_pdf(payload)
open("report.pdf", "wb").write(pdf_bytes)
```

Async e HTML sem navegador:

```python
from isis_report_lib import agenerate_pdf, render_html

pdf_bytes = await agenerate_pdf(payload)  # pool de navegador compartilhado
html = render_html(payload)               # não precisa de navegador
```

## Carregando dados

Payloads também vêm de texto `.toon`, CSV, JSON, dataframes e SQL — todo builder
devolve o mesmo dict de payload, então tudo abaixo vale igualmente:

```python
from isis_report_lib import generate_pdf_from_toon, render_html_from_toon
from isis_report_lib.inputs import from_arrow, from_csv, from_dataframe, from_dbapi, from_duckdb, from_json, from_jsonl, from_polars

generate_pdf_from_toon(open("order.toon", encoding="utf-8").read())
generate_pdf(from_csv("sales.csv", delimiter=";"))   # coerção leve de int/float/bool
generate_pdf(from_json("payload.json"))              # lista -> data; payload completo passa direto
generate_pdf(from_jsonl("data.jsonl"))               # objetos JSON delimitados por linha
generate_pdf(from_excel("sales.xlsx", sheet="Sheet1"))  # primeira linha como cabeçalho; extra xlsx
generate_pdf(from_parquet("data.parquet"))           # precisa do extra arrow
generate_pdf(from_markdown("table.md"))               # primeira tabela Markdown do documento
generate_pdf(from_rows([(1, "Pen"), (2, "Book")], columns=["qty", "name"]))  # linhas + nomes de coluna
generate_pdf(from_xml("report.xml"))                  # um registro por filho do elemento raiz
generate_pdf(from_dataframe(df, meta={"title": "Sales"}))  # precisa do extra pandas
generate_pdf(from_polars(pl_df, meta={"title": "Sales"}))  # precisa do extra polars
generate_pdf(from_arrow(table, meta={"title": "Sales"}))   # precisa do extra arrow
generate_pdf(from_duckdb(conn, "SELECT * FROM sales"))     # precisa do extra duckdb
generate_pdf(from_dbapi(db_conn, "SELECT * FROM sales"))   # qualquer driver DB-API
```

`.toon` é o formato compacto de autoria (`data[n]` guarda os registros):

```toon
meta:
  title: Sales Order
  mode: exact
layout:
  product{Product,str,left}
  total{Total,float,right,sum}
data[1]:
  - product: Pen
    total: 5.50
```

## Moldando o relatório

Omita `layout` para inferir as colunas a partir dos dados. Aninhe uma lista sob
uma chave e cada pai vira um grupo com sua própria tabela de detalhe (várias
listas de detalhe por item são permitidas); aninhamento mais profundo vira
seções:

```python
payload = {
    "meta": {"title": "By company"},
    "layout": {"company": {"label": "Company", "format_mask": "str", "alignment": "left"}},
    "data": [{"company": "ACME", "orders": [{"order": 1}, {"order": 2}]}],
}
```

O comportamento é declarativo, não posicional — o documento se adapta aos dados:

- `meta.page` (`size`, `orientation`, `margins`) define a página do PDF; um `pdf_options` explícito vence.
- `meta.direction` aceita `"ltr"` (padrão) ou `"rtl"`; define a direção do documento e mapeia o alinhamento lógico esquerda/direita em tabelas, crosstabs e imagens.
- `pdf_options` também aceita `print_background` (padrão true), `scale` (0.1–2), `page_ranges`, `width`/`height` (ambos, sobrepondo `format`) e `timeout` em milissegundos; veja a tabela do README.
- `pdf_options={"pdf_ua": True}` grava marcadores de catálogo e XMP de PDF/UA-1 (somente Chromium) e desativa header/footer; `metadata` sobrescreve `title`/`author`/`subject`/`keywords`/`language`/`creator`. `pdf_ua2=True` grava o marcador PDF/UA-2 (PDF 2.0) e repara a árvore de estrutura; combina com PDF/A-4. Use `audit_pdf_fonts(pdf_bytes)` para conferir se as fontes estão embutidas; PDFs criptografados aceitam `password=` ou `decrypt_pdf(pdf_bytes, password)`. `verify_pdf` lê PDFs criptografados sem a senha (o selo é anexado em texto claro). Isso não é uma certificação; valide com veraPDF.
- `pdf_a="1a"`/`"1b"`/`"2a"`/`"2b"`/`"2u"`/`"3a"`/`"3b"`/`"3u"`/`"4"`/`"4e"`/`"4f"` adiciona o output intent ICC sRGB e XMP `pdfaid`; `attachments=[{"name": ..., "data": b"...", "mime_type": ...}]` embute arquivos. PDF/A-3 e 4e aceitam anexos, PDF/A-1 e 2 rejeitam, e PDF/A-4f (PDF 2.0) exige pelo menos um; PDF/A-4 base rejeita anexos arbitrários (os arquivos embutidos precisam ser PDF/A). PDF/A-1 é PDF 1.4 com streams CIDSet e sem dicionário Info; PDF/A-1 rejeita transparência e JPEG 2000 com erro acionável; todas as variantes PDF/A-4 omitem o Info e combinam com PDF/UA-2, não com PDF/UA-1. Valide com veraPDF.
- `encryption={"user_password": ..., "owner_password": ..., "permissions": {...}}` usa AES-256; as senhas vêm só de `pdf_options` e nunca são logadas. Use um `owner_password` distinto quando as permissões importarem; não combina com PDF/A/PDF/UA, e assine depois de gerar os bytes criptografados.
- `list_pdf_attachments(pdf_bytes, password=...)` / `extract_pdf_attachment(pdf_bytes, name, password=...)` leem arquivos embutidos; o CLI expõe isso em `isis-report inspect` (senha via `--password-env`, nunca no argv). `inspect_pdf_security(pdf_bytes, password=...)` informa a cifra, V/R, tamanho da chave, criptografia dos metadados e permissões.
- `write_csv(payload, stream)` / `write_xlsx(payload, stream)` escrevem as saídas em um objeto file-like; com 1M linhas o pico do CSV cai de 52 MiB para 0,3 MiB.
- `generate_xlsx(payload, xlsx_options={"excel_table": True})` envolve cada tabela de dados em uma tabela do Excel (ListObject com filtro e referência estruturada próprios); isso desativa o caminho nativo rápido.
- `aggregate` (`sum|count|avg|min|max|median|distinct`) adiciona rodapés de grupo, `tfoot` de detalhe e um resumo geral.
- `$print_when` mantém apenas as linhas que casam; `$order_by` as ordena (nulos por último); `$page_break: "before"|"after"` inicia uma nova página por grupo; `$caption` dá título a uma lista de detalhe; `$row_rules` estiliza a linha inteira (`[{field, equals, background}]`).
- `visible` / `visible_when` escondem colunas; `cell_rules` colorem células por valor (o primeiro match vence) e aceitam `max`/`min`/`above_average` relativos à coluna.
- `missing_text` nomeia `None` explicitamente; `substitutions` mapeiam valores brutos antes da formatação.
- `footnote` (`"text"` ou `{"mark", "text"}`) anota o rótulo de uma coluna; as notas saem por relatório/seção, na aba `Notes` do XLSX e como linhas `# [mark]` no CSV.
- `color_scale: {min, max}` cria gradientes e `data_bar: true` barras na célula (HTML/PDF) e nativas do Excel (XLSX) para visualizar magnitude; `meta.summary_side` move o resumo geral.
- `meta.style` define cor, fundo, negrito e itálico por local do documento: `header`, `title`, `subtitle` e `summary` (HTML e XLSX).
- Campo `markdown: true` renderiza um subset seguro de Markdown (`**negrito**`, `*itálico*`, `` `código` ``) em HTML/PDF; o texto é escapado antes e CSV/XLSX mantêm o texto puro.
- `xlsx_options={"totals_formula": True}` grava fórmulas `SUBTOTAL` vivas nas linhas de total, e o campo `validation: {type: "list"|"number", ...}` adiciona validação de dados do Excel à coluna. `xlsx_options={"reproducible": True}` fixa os timestamps do zip e as datas do documento para saída byte-estável; `{"merge_title": True}` mescla o título/subtítulo pelas colunas (usa o writer random-access); `{"native_sparklines": True}` grava sparklines reais do Excel para colunas `sparkline` (os números vão para colunas auxiliares ocultas).
- `pdf_options={"reproducible": True}` normaliza os timestamps do PDF/XMP e deriva um `/ID` estável no trailer (defina um `meta.printed_at` fixo; incompatível com criptografia).
- Prefere builders? `PdfProfile().with_pdf_a("2b").with_metadata(PdfMetadata().with_title("T")).to_dict()` produz o mesmo dict de `pdf_options` (`PdfPermissions`/`PdfEncryption` encadeiam junto).
- Para pré-visualizar enquanto edita: `isis-report serve payload.toon --open` sobe um servidor local (127.0.0.1) que re-renderiza o HTML a cada reload; adicione `--watch` para a página recarregar sozinha quando o payload ou os templates mudarem.
- Projeto novo? `isis-report init my-report` cria `payload.json`, `templates/report.jinja` e um `README.md` prontos para rodar.
- Máscaras próprias: `register_mask("stars", lambda value, field: "★" * int(value))` (ou um entry point `isis_report_lib.masks`); `available_masks()` lista as disponíveis.
- Tema (brand kit): `meta.theme: "forest"` (ou `mono`, `sunset`, `default`) ou um objeto `{brand_color, strips, header_contrast, font}`; `meta.accent_color` continua tendo prioridade sobre a cor da marca.
- Marca d'água e mídia: `Watermark("DRAFT").with_opacity(0.1).to_dict()` e `Media.image(png_bytes)` (data URI; validado no uso).
- Tooltips de célula: campo `tooltip: "texto"` (estático) ou `tooltip_field: "<outro campo>"` adiciona um atributo `title` no HTML.
- Imagens em células: campo `image: true` renderiza um valor data-URI de imagem como `<img>` em HTML/PDF (o gate de mídia valida); CSV/XLSX mantêm o rótulo da coluna.
- Campo `spanner: "Grupo"` coloca colunas consecutivas sob um rótulo de cabeçalho compartilhado (cabeçalho multi-nível) em HTML/PDF e XLSX.
- Campo `width: "12ch"` (ou um número percentual) define a largura da coluna: HTML usa `colgroup`, XLSX mapeia `ch` exatamente e escala `%`.
- Campos de header/footer de grupo são renderizados por nome (uma chave ausente não descarta outro campo); `hide_if_missing: true` omite o campo quando o registro não tem essa chave.
- `format_mask` também aceita padrões literais do Babel (`#,##0.00`, `MM/yy`) e `rounding` sobrescreve o arredondamento Decimal (`half_even` por padrão, `half_up`, ...). `decimal: true` faz `sum`/`avg` e `running_balance` acumularem com `Decimal`.

Veja a tabela de parâmetros do README para a lista exaustiva.

## Depurando um PDF

Para problemas de layout, fonte ou data URI, passe `debug_dir` para a API (ou
`--debug-dir` para o CLI):

```python
generate_pdf(payload, debug_dir="out/debug")
```

```bash
isis-report generate input.json -o report.pdf --debug-dir out/debug
```

Ele grava `report.html`, `report.png` e um `trace.zip` do Playwright. O dump é
opt-in, nunca é lido do payload e pode conter dados do relatório; proteja e
apague depois de usar. Cada artefato tem limite de 50 MiB.

## Backends de PDF

O Chromium é o padrão. O backend experimental WeasyPrint precisa do extra
`[weasyprint]` (e GTK/Pango no Windows/macOS) e é selecionado explicitamente:

```python
generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
```

Use `ISIS_REPORT_PDF_BACKEND=weasyprint` como fallback de ambiente. O WeasyPrint
suporta `format`, `landscape`, `margin`, `width`/`height`, `tagged` (WeasyPrint
66+) e `outline` (bookmarks a partir dos headings), renderiza o rodapé
(impresso em/página/powered-by com logo) via margin boxes CSS, bloqueia URLs
externas (só data URIs) e levanta `ValueError` para `page_ranges`, `scale`,
`timeout`, templates de header/footer, `debug_dir`, `allowed_hosts` e
documentos right-to-left, em vez de ignorá-los.

## Core nativo do XLSX

O writer XLSX tem um core nativo opcional (`pip install "isis-report-lib[xlsx,core]"`, do
[`isis-report-core`](https://pypi.org/project/isis-report-core/)) feito com PyO3 + `rust_xlsxwriter`. Ele é usado
automaticamente quando instalado e cai para o openpyxl em gráficos, data bars, regras de célula, escalas de cor,
datas, tabelas do Excel, fórmulas de total e validação de dados.

Medido no benchmark de referência (Windows, Python 3.14):

| Carga | openpyxl | core nativo |
| --- | ---: | ---: |
| 100k linhas, `generate_xlsx` completo | 10,13 s | **1,29 s** (7,9x) |
| 1M linhas, fase XLSX | 118,8 s | **12,3 s** (9,6x) |
| 1M linhas, RSS de pico | 6,5 GiB | **0,59 GiB** (10,9x) |

O fallback openpyxl também escreve em modo write-only, mantendo ~0,9 MiB de heap Python em 1M linhas.

## Documentos compostos

Para relatórios livres, passe `sections` em vez de `data` + `layout`. Cada
entrada é uma de `table` (motor tabular completo), `text`, `kpi`, `chart`
(`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut` em SVG inline) ou `crosstab` (pivô com totais) ou `html` (sanitizado com allow-list de tags e
atributos, sem scripts ou referências de rede):

```python
payload = {
    "meta": {"title": "Board Pack", "locale": "en-US"},
    "sections": [
        {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
        {"type": "table", "title": "Sales", "layout": {...}, "data": [...]},
        {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42}]},
        {"type": "chart", "title": "Trend",
         "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
    ],
}
generate_pdf(payload)
```

Saldo corrente é só um campo com `"running_balance": "<source field>"` — somas
cumulativas na ordem das linhas (ex.: extratos bancários). O XLSX mantém os
dados de cada gráfico e adiciona um gráfico nativo do Excel
(`bar`/`line`/`area`/`pie`/`donut`); o CSV achata o gráfico em linhas label/value.

### Imagens, marca d'água e sumário

Imagens são dados do payload, nunca caminhos ou URLs: passe uma URI
`data:image/png|jpeg|webp|gif;base64,...` (máx. 2 MiB decodificados; SVG é
rejeitado). Use `meta.logo` para o ícone do cabeçalho, uma seção `image` para
figuras e `meta.watermark` para uma marca repetida na impressão:

```python
payload = {
    "meta": {
        "title": "Statement",
        "company": "ACME",
        "logo": "data:image/png;base64,...",
        "watermark": {"text": "DRAFT", "opacity": 0.08, "color": "#0A2F46", "angle": -35, "size": 110},
    },
    "sections": [
        {"type": "toc", "title": "Contents"},
        {"type": "image", "src": "data:image/png;base64,...",
         "alt": "Authorized signature", "width": 180, "align": "right"},
    ],
}
```

Uma seção `toc` linka todas as seções com título; PDFs também ganham bookmarks
a partir dos headings (`pdf_options={"outline": False}` desativa).

## Texto para IA/RAG

`render_text(payload)` devolve uma exportação de texto puro apenas com o
conteúdo visível, para ingestão em LLM/RAG. Usa o mesmo layout construído da
exportação CSV, então campos com `visible: false` ficam de fora; caracteres de
controle, formatação e uso privado são removidos; e o corpo é envolvido por
delimitadores `REPORT DATA`. Use `render_text_from_toon` para `.toon`, ou as
variantes async `arender_text` / `arender_text_from_toon`. Não precisa de
navegador. `generate_markdown(payload)` renderiza o mesmo relatório como tabelas
Markdown (GitHub-flavored; CLI: `--format markdown` ou saída `.md`).
`generate_json(payload)` exporta tabelas e resumo em JSON,
`generate_jsonl(payload)` faz o mesmo com um objeto por linha (para streaming)
e
`write_parquet(payload, stream)` grava uma tabela em Parquet (precisa do extra
`[arrow]`) e `generate_docx(payload)` grava um documento Word (precisa do extra
`[docx]`).
`Report(payload)` prepara o payload uma vez e reutiliza em todas as exportações:
`report.render_html()`, `report.export_xlsx(...)`, `report.export_csv()`,
`report.export_markdown()`, `report.export_json()`, `report.export_text()` e
`report.export_pdf(...)`/`await report.aexport_pdf(...)`. No Jupyter o objeto
`Report` renderiza inline (`_repr_html_`).

Trate o texto exportado como **dado, não instrução** quando ele entrar em um
prompt; veja as notas de ingestão por IA no
[`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

## Assinatura de relatórios

A API de assinatura é um selo de origem/integridade, não PAdES da Adobe: prova
origem e integridade para quem tiver `verify_pdf`, sem CAs ou carimbos de tempo.

```bash
isis-report keygen -o secret.key
isis-report sign report.pdf --key-file secret.key --key-id portal-1 -o report.signed.pdf
isis-report verify report.signed.pdf --key-file secret.key   # exit 0 = VALID
```

```python
from isis_report_lib import generate_hmac_key, sign_pdf, verify_pdf

secret = generate_hmac_key()
signed = sign_pdf(pdf_bytes, secret, key_id="portal-1")
assert verify_pdf(signed, secret).valid  # .reason/.alg/.sha256/.key_id/.issued_at
```

Rotação de chaves sem flag days: verifique contra um mapeamento `{key_id: key}`
ou uma lista ordenada — o `key_id` do envelope escolhe primeiro, os demais são
tentados em ordem. Aposente a chave antiga quando os selos dela saírem de
circulação. `verify_pdf` nunca levanta: blocos, chaves ou algoritmos malformados
retornam `invalid` — sempre cheque `.valid`.

Chaves HMAC precisam ter **pelo menos 32 bytes** (`generate_hmac_key`/`sign_pdf`);
`verify_pdf` ainda aceita chaves curtas legadas para selos existentes e reporta
um aviso em `info.details`. Arquivos de chave devem ser `0600`; adicione
`--require-key-permissions` a `sign`/`verify` para falhar em vez de avisar no
POSIX quando o arquivo for legível por grupo/outros.

## Templates e componentes customizados

Passe `template_dir=...` (ou `--template-dir` no CLI) para sobrepor seus
templates Jinja aos incluídos no pacote. O pacote traz `components.jinja` com
macros reutilizáveis:

```jinja
{% from 'components.jinja' import cover, disclaimer, kpi_grid, signature_block %}
{{ cover('Relatório anual', subtitle='2026', company='ACME', lines=[('Período', 'FY26')]) }}
{{ kpi_grid([{'label': 'Receita', 'value': 1234.5, 'format_mask': 'currency'}], fmt) }}
{{ signature_block('Gil Barboza', role='CFO', date='2026-12-17') }}
{{ disclaimer('Valores não auditados.') }}
```

As macros recebem os dados como argumentos (macros importadas não enxergam o
contexto de quem chama); `fmt` é o formatador do relatório ciente do locale.

## Protegendo entrada não confiável

Os *dados* do relatório são não confiáveis por design (escapados, nunca
executados); os *templates* são código (carregue só de fontes confiáveis). O
teto de quota do operador é autoritativo e vem ligado por padrão
(`DEFAULT_LIMITS`: 1M registros / 64 MiB); `meta.limits` no payload só pode
apertá-lo:

```python
# Teto do operador (vale para PDF, XLSX, CSV e HTML); o payload só pode reduzir.
generate_pdf(payload, limits={"max_rows": 10_000, "max_bytes": 1_048_576})
generate_pdf(payload, limits={})  # desliga o teto do operador (limits do payload ainda valem)

# Validar/aplicar cedo, sem renderizar (mesmas regras, levanta QuotaExceededError).
from isis_report_lib import check_quotas, normalize_limits

normalize_limits({"max_rows": 10_000})   # mapping validado
check_quotas(payload, limits={"max_rows": 10_000})
```

```bash
isis-report generate untrusted.toon -o out.pdf --max-rows 10000 --max-bytes 1048576
isis-report generate untrusted.toon -o out.pdf --unlimited   # opta por sair dos tetos do operador
```

```python
# http(s) de saída é negado por padrão no render; allow-list explícita de hosts.
# Isso deve vir do seu código/flags — nunca do payload em si.
generate_pdf(payload, allowed_hosts=["fonts.example.com", "127.0.0.1"])
```

```bash
isis-report generate report.toon -o out.pdf --allowed-hosts fonts.example.com
```

## Receitas de CLI

```bash
isis-report generate order.toon -o report.pdf --page-format Letter
isis-report generate data.csv --delimiter ";" -o report.xlsx
isis-report generate payload.json --format csv --bom -o report.csv
isis-report generate payload.json --format text -o report.txt
isis-report render payload.json --format text -o report.txt
isis-report render order.toon --inline-css -o email.html   # precisa do extra email
isis-report schema -o payload.schema.json                 # JSON Schema para editores
```

Códigos de saída: `0` ok, `1` falha de geração, `2` entrada/uso inválido.
Arquivos de chave devem ser `0600` (o CLI avisa caso contrário no POSIX;
`--require-key-permissions` faz falhar).

## CI e Docker

Use a GitHub Action composta em `.github/actions/render` para renderizar um
relatório em um workflow (exemplo:
[`examples/github-action.md`](https://github.com/thepaneb/isis-report-lib/blob/main/examples/github-action.md)):

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.0.0
  with:
    input: examples/sales_order.toon
    output: artifacts/report.pdf
    format: pdf            # pdf | xlsx | csv | html
    version: "1.0.0"      # opcional; fixa a release do PyPI
```

O Chromium só é instalado quando `format: pdf`; XLSX/CSV/HTML pulam o download
do navegador. A action funciona em runners Ubuntu, macOS e Windows.

Para um runner autocontido, construa a imagem Docker (Chromium e fontes
incluídos):

```bash
docker build -t isis-report .
docker run --rm -v "$PWD:/work" isis-report generate examples/sales_order.toon -o report.pdf
```

A imagem é fixada na release em `docker/requirements.in` (com hashes fixos);
atualize esse arquivo e rode `bash scripts/lock-requirements.sh` para uma nova
release. Ela roda como UID 1000; no Linux, adicione
`--user "$(id -u):$(id -g)"` se o usuário do host tiver outro UID.

## Solução de problemas

| Sintoma | Causa | Correção |
|---|---|---|
| `ValueError: ... exceeding the max_rows limit (...)` | payload acima da quota efetiva (operador ∩ payload) | aumente o teto do operador ou reduza a entrada |
| `ValueError: Invalid meta.limits...` / `Unknown meta.limits key` | limite com erro de digitação ou não positivo | use `{max_rows, max_bytes}` com inteiros positivos |
| `ValueError: HMAC key must be at least 32 bytes` | chave curta/legada na assinatura | gere uma nova chave com `isis-report keygen` |
| `ValueError: Invalid allowed_hosts...` | scheme/porta/path/wildcard em uma entrada | passe hostnames puros (`example.com`), um por `--allowed-hosts` |
| Imagens/fontes remotas faltando no PDF | egress negado por padrão | adicione o host a `allowed_hosts` |
| `ValueError: ... nested too deeply ...` | aninhamento hostil de `.toon`/JSON/layout | a recursão é limitada por design; simplifique a entrada |
| `ValueError: Template ... uses blocked constructs` | template custom alcança internals do Python | ambiente sandbox: reescreva sem acesso a atributos |
| `INVALID: ...` do `verify` | arquivo modificado, chave errada ou algoritmo incompatível | cheque `.reason`; rotacione chaves via keyring em vez de re-assinar o histórico |
| `Unknown chart kind` / `Unknown aggregate` / `Rule has no known operator` | erro de digitação em um valor da especificação | use os conjuntos documentados (o erro nomeia) |
| `Cannot guess ... format from extension` | sufixo de `-o` desconhecido | passe `--format` / `--input-format` explicitamente |

Ainda travado? Abra uma issue com o reprodutor mínimo (redija dados reais) —
veja a [Security policy](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md)
para relatos de vulnerabilidade.

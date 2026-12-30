# Livro de receitas

Receitas para copiar e colar para formatos comuns de relat\u00f3rio, reunidas de
issues resolvidas e migra\u00e7\u00f5es reais. Cada receita \u00e9 um payload completo que
voc\u00ea pode adaptar; rode `isis-report validate payload.json` para conferir antes
de gerar. Para a lista exaustiva de op\u00e7\u00f5es veja o
[README](https://github.com/thepaneb/isis-report-lib#readme), e para a
compara\u00e7\u00e3o banda a banda com o JasperReports veja o
[guia de migra\u00e7\u00e3o](../jasper-migration.md).

## Grupos aninhados com tabela de detalhe

Uma lista filha plana vira uma tabela de detalhe; `$caption` d\u00e1 o t\u00edtulo e
`aggregate` adiciona a linha de totais.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Orders", "locale": "en-US"},
    "layout": {
        "customer": {"label": "Customer", "format_mask": "str"},
        "orders": {
            "order": {"label": "Order", "format_mask": "int"},
            "items": {
                "$caption": "Line items",
                "product": {"label": "Product"},
                "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"},
                "amount": {"label": "Amount", "format_mask": "currency", "aggregate": "sum", "decimal": True},
            },
        },
    },
    "data": [
        {
            "customer": "ACME",
            "orders": [
                {"order": 750, "items": [{"product": "Pen", "qty": 2, "amount": 5.50}]},
                {"order": 751, "items": [{"product": "Notebook", "qty": 5, "amount": 20.00}]},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Totais exatos de dinheiro e arredondamento

`decimal: True` acumula `sum`/`avg` com `Decimal` em vez de floats, e
`rounding` escolhe o modo de arredondamento Decimal para m\u00e1scaras num\u00e9ricas.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Decimal totals", "locale": "en-US"},
    "layout": {
        "item": {"label": "Item"},
        "amount": {"label": "Amount", "format_mask": "currency", "aggregate": "sum", "decimal": True},
        "rate": {"label": "Rate", "format_mask": "#,##0.00", "rounding": "half_up"},
    },
    "data": [
        {"item": "A", "amount": 0.1, "rate": 1.005},
        {"item": "B", "amount": 0.2, "rate": 2.675},
    ],
}
generate_pdf(payload)
```

## Extrato com saldo corrente

`running_balance: "<source field>"` calcula somas cumulativas na ordem das
linhas; use `decimal: True` para dinheiro.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Account statement", "sub_title": "January", "locale": "en-US"},
    "layout": {
        "moves": {
            "date": {"label": "Date", "format_mask": "date"},
            "desc": {"label": "Description"},
            "amount": {"label": "Amount", "format_mask": "currency", "decimal": True},
            "balance": {
                "label": "Balance",
                "format_mask": "currency",
                "running_balance": "amount",
                "decimal": True,
            },
        }
    },
    "data": [
        {
            "moves": [
                {"date": "01/31/2024", "desc": "Opening", "amount": 0},
                {"date": "01/31/2024", "desc": "Invoice #101", "amount": 2500},
                {"date": "01/31/2024", "desc": "Office supplies", "amount": -320.5},
            ]
        }
    ],
}
generate_pdf(payload)
```

## Filtrar, ordenar e quebrar p\u00e1gina

`$print_when` e `$order_by` valem para a lista que os cont\u00e9m; `$page_break`
for\u00e7a uma quebra de p\u00e1gina em volta de cada linha de grupo (HTML/PDF).

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Active orders", "locale": "en-US"},
    "layout": {
        "customer": {"label": "Customer"},
        "orders": {
            "$print_when": {"field": "status", "not_equals": "cancelled"},
            "$order_by": "-order",
            "$page_break": "before",
            "order": {"label": "Order", "format_mask": "int"},
            "status": {"label": "Status"},
            "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": True},
        },
    },
    "data": [
        {
            "customer": "ACME",
            "orders": [
                {"order": 1, "status": "paid", "total": 10},
                {"order": 2, "status": "cancelled", "total": 5},
                {"order": 3, "status": "paid", "total": 7},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Destacar linhas e valores

`cell_rules` estiliza uma c\u00e9lula, `$row_rules` estiliza a linha inteira quando
casa (HTML/PDF e XLSX), `color_scale` adiciona um gradiente e `data_bar: True`
desenha barras na c\u00e9lula.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Review", "locale": "en-US"},
    "layout": {
        "items": {
            "$row_rules": [{"field": "status", "equals": "late", "background": "#ffeeee", "bold": True}],
            "status": {"label": "Status", "cell_rules": [{"equals": "late", "color": "#C00000", "bold": True}]},
            "qty": {"label": "Qty", "format_mask": "int", "data_bar": True},
            "score": {"label": "Score", "format_mask": "int", "color_scale": {"min": "#ffffff", "max": "#ffcccc"}},
        }
    },
    "data": [
        {
            "items": [
                {"status": "ok", "qty": 3, "score": 80},
                {"status": "late", "qty": 8, "score": 40},
            ]
        }
    ],
}
generate_pdf(payload)
```

## Larguras de coluna, cabe\u00e7alhos agrupados e valores ausentes

`width` aceita um comprimento CSS ou um n\u00famero de percentual; `spanner` agrupa
colunas consecutivas sob um cabe\u00e7alho; `missing_text`, `substitutions` e
`hide_if_missing` tratam valores ausentes ou codificados.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Compact layout", "locale": "en-US"},
    "layout": {
        "orders": {
            "order": {"label": "Order", "format_mask": "int", "width": "8ch"},
            "qty": {"label": "Qty", "format_mask": "int", "spanner": "Amounts"},
            "price": {"label": "Price", "format_mask": "currency", "spanner": "Amounts"},
            "code": {
                "label": "Code",
                "missing_text": "n/a",
                "substitutions": {"A": "Active", "I": "Inactive"},
            },
            "internal": {"label": "Internal", "visible": False},
            "city": {"label": "City", "hide_if_missing": True},
            "items": {"product": {"label": "Product"}, "qty": {"label": "Qty", "format_mask": "int"}},
        }
    },
    "data": [
        {
            "orders": [
                {"order": 1, "qty": 2, "price": 1.5, "code": "A", "items": [{"product": "Pen", "qty": 2}]},
                {"order": 2, "qty": 5, "price": 4.0, "code": None, "items": [{"product": "Book", "qty": 5}]},
            ]
        }
    ],
}
generate_pdf(payload)
```

## Notas de rodap\u00e9, notas de fonte e c\u00e9lulas Markdown

`footnote` marca o r\u00f3tulo da coluna e lista a nota por relat\u00f3rio ou se\u00e7\u00e3o;
`markdown: True` renderiza um subconjunto seguro de Markdown (`**bold**`,
`*italic*`, `` `code` ``) em HTML/PDF enquanto CSV/XLSX mant\u00eam o texto puro.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Audited figures", "locale": "en-US", "source_note": "Source: ERP export."},
    "layout": {
        "account": {"label": "Account", "footnote": "Audited figures."},
        "note": {"label": "Note", "markdown": True},
    },
    "data": [{"account": "Cash", "note": "**Reviewed** by `finance`."}],
}
generate_pdf(payload)
```

## Temas de marca, logotipo e marca d'\u00e1gua

A aplica\u00e7\u00e3o l\u00ea os bytes da imagem e codifica com `Media.image`; o payload em
si nunca cont\u00e9m caminhos de arquivo ou URLs.
`Watermark("DRAFT").with_opacity(0.08).to_dict()` monta a marca de impress\u00e3o e
`meta.theme` escolhe um kit de marca (`default`, `mono`, `forest`, `sunset`, `ocean`, `slate`, `midnight`); um objeto de tokens personalizado é combinado sobre `default`.

```python
from pathlib import Path

from isis_report_lib import Media, Watermark, generate_pdf

payload = {
    "meta": {
        "title": "Brand kit",
        "company": "ACME",
        "locale": "en-US",
        "theme": "forest",
        "logo": Media.image(Path("logo.png").read_bytes()),
        "watermark": Watermark("DRAFT").with_opacity(0.08).to_dict(),
        "style": {"title": {"color": "#0A2F46"}},
    },
    "layout": {
        "item": {"label": "Item"},
        "total": {"label": "Total", "format_mask": "currency", "decimal": True},
    },
    "data": [{"item": "Pen", "total": 5.5}],
}
generate_pdf(payload)
```

## Fonte de marca a partir de um data URI

Uma fonte customizada vive no template como `@font-face` com data URI; o
payload nunca referencia caminho ou URL. Gere o template com os bytes WOFF2
codificados uma vez e renderize com `template_name="brand.jinja"`:

```python
from base64 import b64encode
from pathlib import Path

font = b64encode(Path("brand.woff2").read_bytes()).decode("ascii")
template = """{% extends 'tabular.jinja' %}
{% block head %}
<style>
@font-face {
  font-family: 'Brand Sans';
  src: url('data:font/woff2;base64,__FONT__') format('woff2');
  font-weight: 400 700;
  font-style: normal;
}
:root { --custom-font: 'Brand Sans', Arial, sans-serif; }
</style>
{% endblock %}
"""
Path("templates").mkdir(exist_ok=True)
Path("templates/brand.jinja").write_text(template.replace("__FONT__", font), encoding="utf-8")
```

`{% block head %}` renderiza depois da folha de estilos do pacote, então o
override em `:root` prevalece. O Chromium embute e faz subset da fonte no PDF;
estenda `sections.jinja` para documentos compostos. Clientes de email costumam
ignorar `@font-face` em data URI, então mantenha um fallback e confira se a
licença da fonte permite embutir. Veja [templates customizados](custom-templates.md)
para os outros blocos.

## Pacote de conselho composto

Passe `sections` em vez de `data` + `layout` para misturar narrativa, tabelas,
cart\u00f5es de KPI, gr\u00e1ficos e um sum\u00e1rio linkado no mesmo documento. O XLSX
mant\u00e9m os dados das tabelas e gr\u00e1ficos nativos; o CSV achata as se\u00e7\u00f5es.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Board Pack", "sub_title": "Q1", "locale": "en-US"},
    "sections": [
        {"type": "toc", "title": "Contents"},
        {"type": "text", "title": "Highlights", "paragraphs": ["Revenue grew for the second quarter in a row."]},
        {
            "type": "table",
            "title": "Revenue by product",
            "layout": {
                "product": {"label": "Product"},
                "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": True},
            },
            "data": [{"product": "Alpha", "total": 12000}, {"product": "Beta", "total": 8000}],
        },
        {
            "type": "kpi",
            "title": "Key figures",
            "items": [
                {"label": "Orders", "value": 152, "format_mask": "int"},
                {"label": "Churn", "value": 0.02, "format_mask": "percent"},
            ],
        },
        {
            "type": "chart",
            "title": "Quarterly revenue",
            "chart": {"kind": "bar", "labels": ["Q4", "Q1"], "values": [18000, 20000]},
        },
    ],
}
generate_pdf(payload)
```

## Piv\u00f4 crosstab

Uma se\u00e7\u00e3o `crosstab` pivota registros em buckets x medida com totais de
linha, coluna e geral; `rows`, `columns` e `measure` aceitam nomes de campo ou
defini\u00e7\u00f5es `{field, label, format_mask}`.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Sales by region", "locale": "en-US"},
    "sections": [
        {
            "type": "crosstab",
            "title": "Sales by region x quarter",
            "data": [
                {"region": "North", "quarter": "Q1", "total": 10},
                {"region": "North", "quarter": "Q2", "total": 20},
                {"region": "South", "quarter": "Q1", "total": 5},
            ],
            "rows": {"field": "region", "label": "Region"},
            "columns": {"field": "quarter", "label": "Quarter"},
            "measure": {"field": "total", "label": "Sales", "format_mask": "currency"},
            "function": "sum",
        }
    ],
}
generate_pdf(payload)
```

## Pasta de trabalho Excel com tabelas, f\u00f3rmulas e valida\u00e7\u00e3o

`generate_xlsx` precisa do extra `[xlsx]` e n\u00e3o usa navegador. `excel_table`
envolve a tabela num ListObject, `totals_formula` escreve f\u00f3rmulas `SUBTOTAL`
vivas, `merge_title` mescla o t\u00edtulo entre as colunas e `reproducible` fixa datas
do zip/documento; o campo `validation` adiciona valida\u00e7\u00e3o de dados do Excel.

```python
from pathlib import Path

from isis_report_lib import generate_xlsx

payload = {
    "meta": {"title": "Review", "sub_title": "Q1", "locale": "en-US"},
    "layout": {
        "status": {"label": "Status", "validation": {"type": "list", "values": ["ok", "late"]}},
        "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum", "validation": {"type": "number", "min": 0, "max": 100}},
        "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": True},
    },
    "data": [
        {"status": "ok", "qty": 2, "total": 10.5},
        {"status": "late", "qty": 5, "total": 20.0},
    ],
}
workbook = generate_xlsx(
    payload,
    xlsx_options={"excel_table": True, "totals_formula": True, "merge_title": True, "reproducible": True},
)
Path("review.xlsx").write_bytes(workbook)
```

## Arquivo PDF/A reproduz\u00edvel

Use os builders de op\u00e7\u00e3o para PDF/A mais metadados, mantenha `meta.printed_at`
fixo e ligue `reproducible` para sa\u00edda est\u00e1vel em bytes; o resultado \u00e9 um
marcador, n\u00e3o uma certifica\u00e7\u00e3o (valide com veraPDF).

```python
from isis_report_lib import PdfMetadata, PdfProfile, generate_pdf

payload = {
    "meta": {"title": "Archive copy", "printed_at": "2026-01-01 00:00:00", "locale": "en-US"},
    "layout": {"item": {"label": "Item"}, "total": {"label": "Total", "format_mask": "currency"}},
    "data": [{"item": "Pen", "total": 5.5}],
}
options = (
    PdfProfile()
    .with_pdf_a("2b")
    .with_metadata(PdfMetadata().with_title("Archive copy").with_language("en-US"))
    .with_option("reproducible", True)
    .to_dict()
)
generate_pdf(payload, pdf_options=options)
```

```bash
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible
```

## Nota híbrida Factur-X {#factur-x-hybrid-invoice}

Factur-X/ZUGFeRD embute o XML CII fornecido pela aplicação em um PDF PDF/A-3b.
A biblioteca o anexa como `factur-x.xml` com o relacionamento `/Data` e o
schema de extensão XMP FX, seleciona PDF/A-3b, rejeita outros perfis PDF/A e
criptografia, e rejeita XML vazio/grande demais/`DOCTYPE`/`ENTITY`. Os níveis
são `minimum`, `basic-wl`, `basic`, `en16931` (padrão) e `extended`. Ela não
gera nem valida o esquema do XML: valide-o com ferramentas externas de
Factur-X e valide o PDF com veraPDF.

```python
from pathlib import Path

from isis_report_lib import FacturX, generate_pdf

payload = {
    "meta": {"title": "Nota 2026-001", "company": "ACME", "locale": "pt-BR"},
    "layout": {
        "item": {"label": "Item"},
        "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": True},
    },
    "data": [{"item": "Caneta", "total": 5.5}],
}
xml = Path("factur-x.xml").read_text(encoding="utf-8")
pdf = generate_pdf(payload, pdf_options={"factur_x": FacturX(xml, level="en16931")})
Path("invoice.pdf").write_bytes(pdf)
```

```bash
isis-report generate invoice.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report inspect invoice.pdf --json   # lista factur-x.xml com /Data
```

## Geração em lote e preview ao vivo

O CLI renderiza um diret\u00f3rio inteiro num comando; `--json` emite um evento por
arquivo para scripts, e `serve --watch` recarrega o preview enquanto voc\u00ea edita.

```bash
isis-report generate reports/ -o out/ --format pdf --json
isis-report generate reports/ -o out/ --format csv --quiet
isis-report serve report.toon --open --watch
```


## Migrando de pandas Styler e Great Tables

`Styler` e `Great Tables` (`GT`) encadeiam métodos de apresentação em um
dataframe. O `isis-report-lib` separa dados e apresentação em um payload, então
a mesma tabela é renderizada como PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL,
DOCX ou Parquet.

Antes (`pandas` Styler):

```python
(
    df.style.format({"qty": "{:,.0f}", "total": "${:,.2f}", "margin": "{:.1%}"})
    .bar(subset=["qty"], color="#1B7A3D")
    .background_gradient(subset=["margin"], cmap="RdYlGn")
    .apply(lambda row: "background-color: #FFEEEE" if row["total"] < 0 else "", axis=1)
    .set_tooltips({"product": "Product name"})
)
```

Depois (um payload; chame `generate_pdf`, `generate_xlsx` ou outro gerador):

```python
from isis_report_lib import generate_xlsx

payload = {
    "meta": {"title": "Orders", "locale": "en-US"},
    "layout": {
        "items": {
            "$row_rules": [{"field": "total", "lt": 0, "background": "#FFEEEE"}],
            "product": {"label": "Product", "tooltip": "Product name"},
            "qty": {"label": "Qty", "format_mask": "int", "data_bar": True, "aggregate": "sum"},
            "total": {
                "label": "Total",
                "format_mask": "currency",
                "aggregate": "sum",
                "decimal": True,
                "cell_rules": [{"lt": 0, "color": "#C00000", "bold": True}],
            },
            "margin": {
                "label": "Margin",
                "format_mask": "percent",
                "rounding": "half_even",
                "color_scale": {"min": "#f8696b", "max": "#63be7b"},
            },
            "internal_id": {"label": "ID", "visible": False},
        }
    },
    "data": [
        {
            "items": [
                {"product": "Pen", "qty": 2, "total": 20.0, "margin": 0.25, "internal_id": "A1"},
                {"product": "Book", "qty": 1, "total": -5.0, "margin": -0.05, "internal_id": "A2"},
            ]
        }
    ],
}
generate_xlsx(payload)
```

Antes (`Great Tables`):

```python
from great_tables import GT, loc

(
    GT(df)
    .tab_header(title="Orders", subtitle="Q4")
    .tab_spanner(label="Amounts", columns=["qty", "total"])
    .fmt_number(columns="qty", decimals=0)
    .fmt_currency(columns="total", currency="USD")
    .data_color(columns="margin", palette=["#f8696b", "#63be7b"])
    .tab_footnote("Audited figures.", locations=loc.body(columns="total"))
    .cols_hide(columns="internal_id")
)
```

Depois, reutilize o payload acima e acrescente cabeçalho, spanner, nota de
rodapé e opções de valores ausentes:

```python
payload["meta"].update({"sub_title": "Q4"})
payload["layout"]["items"].update(
    {
        "qty": {"label": "Qty", "format_mask": "int", "spanner": "Amounts", "aggregate": "sum"},
        "total": {
            "label": "Total",
            "format_mask": "currency",
            "spanner": "Amounts",
            "aggregate": "sum",
            "decimal": True,
            "footnote": "Audited figures.",
        },
        "note": {"label": "Note", "markdown": True},
        "city": {"label": "City", "hide_if_missing": True},
    }
)
```

| Styler / Great Tables | Opção do payload |
| --- | --- |
| `.format(...)`, `.fmt_number`, `.fmt_currency`, `.fmt_percent` | `format_mask` do campo (`int`/`float`/`currency`/`percent`/padrão literal), `meta.locale`, `meta.currency`, `rounding` e `decimal: true` para agregados exatos |
| `.bar(...)`, `data_color(method="bar")` | campo `data_bar: true` (barras na célula em HTML/PDF e nativas no Excel em XLSX) |
| `.background_gradient(...)`, `data_color(...)` | campo `color_scale: {"min": ..., "max": ...}` |
| `.apply(..., axis=1)`, `tab_style(loc.body(...))` | `$row_rules` do nível para a linha inteira ou `cell_rules` do campo para uma célula; `meta.style` para cabeçalho/título |
| `.set_tooltips(...)` | `tooltip` (texto estático) ou `tooltip_field` (valor de outro campo); apenas HTML/PDF |
| `tab_footnote`, `tab_source_note` | `footnote` do campo, `source` da seção ou `meta.source_note` |
| `cols_hide`, `hide` | omitir o campo de `layout` ou usar `visible: false` (todas as saídas) |
| `sub_missing`, `missing_text` | `missing_text`, `substitutions` e `hide_if_missing` do campo |
| `md(...)` / células Markdown | campo `markdown: true` (subconjunto seguro negrito/itálico/código em HTML/PDF; CSV/XLSX mantêm texto puro) |
| `tab_spanner`, `cols_width` | `spanner` e `width` do campo (`"12ch"` ou percentual) |
| `groupby` / `pivot_table` | grupos aninhados em `layout`, `aggregate` do campo e uma seção `crosstab` |
| `tab_header`, `set_caption` | `meta.title`/`meta.sub_title` ou `title` da seção |

O que não mapeia diretamente:

- Cadeias de CSS/HTML cru (`.set_table_styles`, blocos `<style>`, seletores CSS,
  callbacks JavaScript) não têm equivalente no payload. Use `meta.theme`,
  `meta.style`, `cell_rules`/`color_scale` ou um template Jinja customizado; o
  renderizador nunca injeta CSS ou HTML cru dos dados do payload.
- Nomes de colormaps arbitrários do `matplotlib` viram cores explícitas em
  `color_scale: {"min": ..., "max": ...}`; não há consulta de colormap.
- Callbacks Python por célula além de regras declarativas podem ser
  pré-calculados na aplicação ao montar as linhas; os dados do payload nunca
  são executados.
- `Styler` gera apenas HTML; use os geradores do payload quando também precisar
  de PDF, XLSX, CSV, Markdown, DOCX ou Parquet a partir do mesmo relatório.

## Configuração do cliente MCP e ferramentas de inspeção

Aponte um cliente MCP para o servidor stdio; as ferramentas reutilizam a
validação, quotas e sanitização da biblioteca (`render_html`,
`render_text`, `generate_csv`, `generate_markdown`, `generate_json`,
`generate_jsonl`, `render_chart`, `qr_code`, `validate_payload`,
`payload_schema`, `lint_template`, `inspect_pdf_structure`, `diff` (alias
`diff_payloads`), `export_xlsx`, `export_docx`, `write_parquet`).

```json
{
  "mcpServers": {
    "isis-report": {
      "command": "isis-report-mcp"
    }
  }
}
```

`validate_payload` valida um payload e devolve um resumo JSON (`valid`,
título/locale, contagens de linhas/colunas por tabela e contagens `summary` e
`sections`); `diff` (alias `diff_payloads`) compara duas strings JSON de payload
(`format` padrão `html`); `inspect_pdf_structure` aceita bytes `pdf_base64` em memória e
`format` `json`/`text`; as ferramentas reportam falhas de validação com
`isError: true` e `structuredContent.field`. `render_html` aceita
`template_dir`/`template_name` opcionais para templates customizados locais
confiáveis, além de `inline_css` e `interactive`; tipos de opção inválidos
reportam `structuredContent.field`.

## Spec de gráfico para SVG

`isis-report chart` renderiza qualquer tipo de gráfico a partir de um arquivo
JSON ou stdin, com o mesmo escape e validação das seções chart e da
ferramenta MCP.

```bash
isis-report chart chart.json -o chart.svg
printf '{"kind":"bar","labels":["A","B"],"values":[3,5]}' | isis-report chart - > chart.svg
```

## QR code em SVG

`qr_code(value, scale=4, border=2, dark="#0A2F46", light="#ffffff", error="m")`
devolve uma string SVG inline; precisa do extra opcional `[barcode]` (segno).
Opções inválidas de `value`/`scale`/`border`/`dark`/`light`/`error` levantam
erros com campo. O CLI e o MCP expõem o mesmo helper.

```python
from pathlib import Path

from isis_report_lib import qr_code

Path("qr.svg").write_text(
    qr_code("https://example.com/order/42", scale=4, border=2, dark="#0A2F46", light="#ffffff", error="h"),
    encoding="utf-8",
)
```

```bash
isis-report qr "https://example.com/order/42" --scale 4 --border 2 --error h -o qr.svg
isis-report barcode "hello" -o hello.svg          # alias
printf 'https://example.com/order/42\n' | isis-report qr - > qr.svg
```

```python
from isis_report_lib.mcp import handle

response = handle(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "qr_code", "arguments": {"value": "https://example.com/order/42", "error": "h"}},
    }
)
svg = response["result"]["content"][0]["text"]
```

A ausência do extra `[barcode]` retorna saída `2` / `isError: true` com a dica
de instalação; argumentos MCP inválidos reportam `structuredContent.field`.

## Fatura (caso real)

Uma fatura típica: campos de cabeçalho, itens, totais e PDF pronto para
impressão. O mesmo payload também exporta para XLSX/CSV.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {
        "title": "Fatura #2026-001",
        "sub_title": "ACME Supplies",
        "locale": "pt-BR",
        "page": {"size": "A4", "orientation": "portrait"},
    },
    "layout": {
        "customer": {"label": "Cliente"},
        "issued_at": {"label": "Emissão", "format_mask": "date"},
        "items": {
            "$caption": "Itens",
            "description": {"label": "Descrição"},
            "qty": {"label": "Qtd", "format_mask": "int", "aggregate": "sum"},
            "unit_price": {"label": "Preço unit.", "format_mask": "currency", "decimal": True},
            "amount": {"label": "Valor", "format_mask": "currency", "aggregate": "sum", "decimal": True},
        },
    },
    "data": [
        {
            "customer": "Contoso Ltda.",
            "issued_at": "2026-12-30",
            "items": [
                {"description": "Consultoria", "qty": 8, "unit_price": 150.00, "amount": 1200.00},
                {"description": "Plano de suporte", "qty": 1, "unit_price": 300.00, "amount": 300.00},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Extrato bancário (caso real)

Extrato com saldo inicial, movimentações e coluna de saldo acumulado.
Use `decimal: True` para valores monetários.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Extrato bancário", "sub_title": "Dezembro 2026", "locale": "pt-BR"},
    "layout": {
        "account": {"label": "Conta"},
        "moves": {
            "date": {"label": "Data", "format_mask": "date"},
            "description": {"label": "Descrição"},
            "amount": {"label": "Valor", "format_mask": "currency", "decimal": True},
            "balance": {"label": "Saldo", "format_mask": "currency", "running_balance": "amount", "decimal": True},
        },
    },
    "data": [
        {
            "account": "001-9",
            "moves": [
                {"date": "2026-12-01", "description": "Saldo inicial", "amount": 1000.00},
                {"date": "2026-12-10", "description": "Salário", "amount": 2500.00},
                {"date": "2026-12-15", "description": "Utilidades", "amount": -320.45},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Board pack semanal (caso real)

Um pacote gerencial de uma página misturando KPIs, tabela e gráficos com
`sections`. Para um exemplo completo executável, veja `examples/board_pack.py`.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Board pack semanal", "sub_title": "Operações", "locale": "pt-BR"},
    "sections": [
        {"type": "kpi", "title": "Destaques", "items": [
            {"label": "Receita", "value": 42000, "format_mask": "currency"},
            {"label": "Pedidos", "value": 84, "format_mask": "int"},
            {"label": "Taxa de reembolso", "value": 0.024, "format_mask": "percent"},
        ]},
        {"type": "table", "title": "Receita por região", "data": [
            {"region": "Norte", "revenue": 25000},
            {"region": "Sul", "revenue": 17000},
        ], "layout": {
            "region": {"label": "Região"},
            "revenue": {"label": "Receita", "format_mask": "currency", "aggregate": "sum"},
        }},
        {"type": "chart", "title": "Pedidos por dia", "chart": {
            "kind": "bar",
            "labels": ["Seg", "Ter", "Qua", "Qui", "Sex"],
            "values": [12, 18, 15, 20, 19],
        }},
        {"type": "text", "title": "Notas", "paragraphs": ["A taxa de reembolso permanece abaixo da meta de 3%."]},
    ],
}
generate_pdf(payload)
```

## Log de auditoria (caso real)

Uma visão de auditoria/exportação com filtro, ordenação e destaque de eventos
de risco. O mesmo payload pode ser validado em CI antes da distribuição.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Log de auditoria", "locale": "pt-BR"},
    "layout": {
        "events": {
            "$order_by": "-at",
            "$print_when": {"field": "status", "in": ["ok", "negado"]},
            "$row_rules": [{"field": "status", "equals": "negado", "background": "#FDECEC", "bold": True}],
            "at": {"label": "Hora", "format_mask": "str"},
            "user": {"label": "Usuário"},
            "action": {"label": "Ação"},
            "status": {"label": "Status"},
            "ip": {"label": "IP"},
        }
    },
    "data": [
        {"events": [
            {"at": "2026-12-30 10:15:00", "user": "alice", "action": "exportar", "status": "ok", "ip": "10.0.0.1"},
            {"at": "2026-12-30 10:20:00", "user": "bob", "action": "login", "status": "negado", "ip": "10.0.0.9"},
            {"at": "2026-12-30 10:25:00", "user": "carol", "action": "excluir", "status": "ignorado", "ip": "10.0.0.3"},
        ]}
    ],
}
generate_pdf(payload)
```

## Comparar dois relatórios no CI

`isis-report diff` renderiza ambos os payloads no formato escolhido e imprime um
diff unificado; código de saída `0` igual, `1` diferente e `2` entrada
inválida. Use `--context N` para ajustar o contexto do diff.

```bash
isis-report diff before.json after.json --format csv --context 3
isis-report diff before.json after.json --format text --locale en-US
```

## Gate de validação em CI {#ci-validation-gate}

Rode `isis-report validate` sobre um projeto, diretório ou arquivo de payloads
no CI com `--json`: código de saída `0` significa limpo, `1` problemas de
validação/template e `2` uso ou entrada inválidos. O JSON mantém `checked` e
`problems` e acrescenta uma entrada em `summaries` por payload com o relatório
consolidado (`valid`, resumo do payload, `limits` efetivos, `template`
variáveis/desconhecidas e `errors`). Passe `--template-dir` e
`--template-name` para validar um template customizado confiável,
`--max-rows`/`--max-bytes` para quotas do operador, ou `--unlimited` para
desligar os limites padrão; `validate` descobre JSON, JSONL, TOON, CSV,
Markdown com tabela, Excel (`.xlsx`/`.xlsm`, com `--sheet`), Parquet e XML
recursivamente (Excel/Parquet precisam de `[xlsx]`/`[arrow]`; XML mantém a
rejeição de DOCTYPE/entidade).

```bash
isis-report validate my-report --template-dir my-report/templates --template-name report.jinja --max-rows 100000 --max-bytes 33554432 --json > validation.json
```

```python
import json
import subprocess
import sys

result = subprocess.run(
    ["isis-report", "validate", "my-report", "--template-dir", "my-report/templates", "--json"],
    capture_output=True,
    text=True,
)
if result.returncode == 2:
    print(result.stderr, file=sys.stderr)
    sys.exit(2)
report = json.loads(result.stdout)
if result.returncode != 0 or any(not entry["summary"]["valid"] for entry in report["summaries"]):
    print(json.dumps(report, indent=2))
    sys.exit(1)
```

O mesmo relatório consolidado está disponível via MCP em `validate_payload`:
falhas de payload/quota retornam `isError: true` com
`structuredContent.field`, enquanto achados de template continuam
`isError: false` com `valid: false` e `errors`.

```python
import json

from isis_report_lib.mcp import handle

response = handle(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "validate_payload",
            "arguments": {
                "payload": json.dumps({"meta": {"title": "Orders"}, "data": [{"item": "Pen"}]}),
                "template_name": "report.jinja",
                "template_dir": "my-report/templates",
                "max_rows": 100000,
                "max_bytes": 33554432,
            },
        },
    }
)
result = response["result"]
if result["isError"]:
    raise SystemExit(f"{result['structuredContent']['field']}: {result['content'][0]['text']}")
report = json.loads(result["content"][0]["text"])
assert report["valid"] is True
```

Use `isis-report diff` ou o MCP `diff_payloads` para comparar saídas no mesmo
gate.

## Inspecionar a árvore de estrutura de um PDF

`isis-report structure` imprime papéis, texto alternativo/real e MCIDs como
texto indentado ou JSON; arquivos criptografados leem a senha de uma variável
de ambiente para nunca expô-la em argv.

```bash
isis-report structure report.pdf --json
PDF_PASSWORD=secret isis-report structure locked.pdf --password-env PDF_PASSWORD
```

## Lint de template antes de publicar

`isis-report lint` segue dependências de extends/include/import e reporta as
variáveis lidas pelo template e nomes desconhecidos. Código `1` indica
variáveis desconhecidas; `--json` imprime `{template, variables, unknown_variables}`.

```bash
isis-report lint templates/report.jinja --input payload.json
isis-report lint templates/report.jinja --input payload.json --json
```

As mesmas verificações estão disponíveis em Python com `lint_template` e
`render_chart`.

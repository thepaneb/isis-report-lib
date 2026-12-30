# Cookbook

Copy-paste recipes for common report shapes, gathered from solved issues and
real migrations. Each recipe is a complete payload you can adapt; run
`isis-report validate payload.json` to check it before generating. For the
exhaustive option list see the
[README](https://github.com/thepaneb/isis-report-lib#readme), and for a
band-by-band comparison with JasperReports see the
[migration guide](../jasper-migration.md).

## Nested groups with a detail table

A flat child list becomes a detail table; `$caption` titles it and
`aggregate` adds a totals row.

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

## Exact money totals and rounding

`decimal: True` accumulates `sum`/`avg` with `Decimal` instead of floats, and
`rounding` chooses the Decimal rounding mode for numeric masks.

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

## Running balance statement

`running_balance: "<source field>"` computes cumulative sums in row order; add
`decimal: True` for money.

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

## Filter, sort and page breaks

`$print_when` and `$order_by` run on the list that holds them; `$page_break`
forces a page break around each group row (HTML/PDF).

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

## Highlight rows and values

`cell_rules` style one cell, `$row_rules` styles the whole matching row
(HTML/PDF and XLSX), `color_scale` adds a gradient and `data_bar: True` draws
in-cell bars.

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

## Column widths, spans and missing values

`width` accepts a CSS length or a percentage number; `spanner` groups
consecutive columns under one header; `missing_text`, `substitutions` and
`hide_if_missing` handle absent or coded values.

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

## Footnotes, source notes and Markdown cells

`footnote` marks a column label and lists the note per report or section;
`markdown: True` renders a safe Markdown subset (`**bold**`, `*italic*`,
`` `code` ``) in HTML/PDF while CSV/XLSX keep the plain text.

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

## Brand themes, logo and watermark

The application reads the image bytes and encodes them with `Media.image`;
the payload itself never contains file paths or URLs.
`Watermark("DRAFT").with_opacity(0.08).to_dict()` builds the print mark and
`meta.theme` selects a brand kit (`default`, `mono`, `forest`, `sunset`, `ocean`, `slate`, `midnight`); a custom token object merges over `default`.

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

## Brand font from a data URI

A custom font lives in the template as a data-URI `@font-face`; the payload
never references a path or URL. Generate the template with the WOFF2 bytes
encoded once, then render with `template_name="brand.jinja"`:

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

`{% block head %}` renders after the bundled stylesheet, so the `:root`
override wins. Chromium embeds and subsets the font in the PDF; extend
`sections.jinja` for composed documents. Email clients often ignore data-URI
`@font-face`, so keep a fallback stack, and check the font license allows
embedding. See [custom templates](custom-templates.md) for the other blocks.

## Composed board pack

Pass `sections` instead of `data` + `layout` to mix narrative, tables, KPI
cards, charts and a linked table of contents in one document. XLSX keeps the
table data and native charts; CSV flattens the sections.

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

## Crosstab pivot

A `crosstab` section pivots records into buckets x measure with row, column
and grand totals; `rows`, `columns` and `measure` accept field names or
`{field, label, format_mask}` definitions.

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

## Excel workbook with tables, formulas and validation

`generate_xlsx` needs the `[xlsx]` extra and no browser. `excel_table` wraps
the data table in a ListObject, `totals_formula` writes live `SUBTOTAL`
formulas, `merge_title` merges the title across the columns and `reproducible`
fixes the zip/document dates; field `validation` adds Excel data validation.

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

## Reproducible PDF/A archive

Use the option builders for PDF/A plus metadata, keep `meta.printed_at` fixed
and enable `reproducible` for byte-stable output; the result is a marker, not
a certification (validate with veraPDF).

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

## Factur-X hybrid invoice {#factur-x-hybrid-invoice}

Factur-X/ZUGFeRD embeds the application-supplied CII XML in a PDF/A-3b PDF.
The library attaches it as `factur-x.xml` with the `/Data` relationship and the
FX XMP extension schema, selects PDF/A-3b, rejects other PDF/A profiles and
encryption, and rejects empty/oversized/`DOCTYPE`/`ENTITY` XML. Levels are
`minimum`, `basic-wl`, `basic`, `en16931` (default) and `extended`. It does not
generate or schema-validate the XML: validate it with external Factur-X tooling
and validate the PDF with veraPDF.

```python
from pathlib import Path

from isis_report_lib import FacturX, generate_pdf

payload = {
    "meta": {"title": "Invoice 2026-001", "company": "ACME", "locale": "en-US"},
    "layout": {
        "item": {"label": "Item"},
        "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": True},
    },
    "data": [{"item": "Pen", "total": 5.5}],
}
xml = Path("factur-x.xml").read_text(encoding="utf-8")
pdf = generate_pdf(payload, pdf_options={"factur_x": FacturX(xml, level="en16931")})
Path("invoice.pdf").write_bytes(pdf)
```

```bash
isis-report generate invoice.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report inspect invoice.pdf --json   # lists factur-x.xml with /Data
```

## Batch generation and live preview

The CLI renders a whole directory in one command; `--json` streams one event
per file for scripts, and `serve --watch` reloads a preview while you edit.

```bash
isis-report generate reports/ -o out/ --format pdf --json
isis-report generate reports/ -o out/ --format csv --quiet
isis-report serve report.toon --open --watch
```


## Migrating from pandas Styler and Great Tables

`Styler` and `Great Tables` (`GT`) chain presentation methods onto a dataframe.
`isis-report-lib` keeps data and presentation separate in one payload, so the
same table renders as PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, DOCX or
Parquet.

Before (`pandas` Styler):

```python
(
    df.style.format({"qty": "{:,.0f}", "total": "${:,.2f}", "margin": "{:.1%}"})
    .bar(subset=["qty"], color="#1B7A3D")
    .background_gradient(subset=["margin"], cmap="RdYlGn")
    .apply(lambda row: "background-color: #FFEEEE" if row["total"] < 0 else "", axis=1)
    .set_tooltips({"product": "Product name"})
)
```

After (one payload; call `generate_pdf`, `generate_xlsx` or any other generator):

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

Before (`Great Tables`):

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

After, reuse the payload above and add the header, spanner, footnote and
missing-value options:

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

| Styler / Great Tables | Payload option |
| --- | --- |
| `.format(...)`, `.fmt_number`, `.fmt_currency`, `.fmt_percent` | field `format_mask` (`int`/`float`/`currency`/`percent`/literal pattern), `meta.locale`, `meta.currency`, field `rounding` and `decimal: true` for exact aggregates |
| `.bar(...)`, `data_color(method="bar")` | field `data_bar: true` (in-cell bars in HTML/PDF and native Excel bars in XLSX) |
| `.background_gradient(...)`, `data_color(...)` | field `color_scale: {"min": ..., "max": ...}` |
| `.apply(..., axis=1)`, `tab_style(loc.body(...))` | level `$row_rules` for the whole row or field `cell_rules` for one cell; `meta.style` for header/title styling |
| `.set_tooltips(...)` | field `tooltip` (static text) or `tooltip_field` (another field's value); HTML/PDF only |
| `tab_footnote`, `tab_source_note` | field `footnote`, section `source` or `meta.source_note` |
| `cols_hide`, `hide` | omit the field from `layout` or set `visible: false` (all outputs) |
| `sub_missing`, `missing_text` | field `missing_text`, `substitutions` and `hide_if_missing` |
| `md(...)` / Markdown cells | field `markdown: true` (safe bold/italic/code subset in HTML/PDF; CSV/XLSX keep plain text) |
| `tab_spanner`, `cols_width` | field `spanner` and `width` (`"12ch"` or a percentage) |
| `groupby` / `pivot_table` | nested `layout` groups, field `aggregate` and a `crosstab` section |
| `tab_header`, `set_caption` | `meta.title`/`meta.sub_title` or the section `title` |

What does not map directly:

- Raw CSS/HTML chains (`.set_table_styles`, custom `<style>` blocks, CSS
  selectors, JavaScript callbacks) have no payload equivalent. Use `meta.theme`,
  `meta.style`, `cell_rules`/`color_scale` or a custom Jinja template; the
  renderer never injects raw CSS or HTML from payload data.
- Arbitrary `matplotlib` color map names become explicit
  `color_scale: {"min": ..., "max": ...}` colors; there is no color map lookup.
- Per-cell Python callbacks beyond declarative rules can be precomputed in the
  application when building the rows; payload data is never executed.
- `Styler` produces HTML only; use the payload generators when you also need
  PDF, XLSX, CSV, Markdown, DOCX or Parquet from the same report.

## MCP client configuration and inspection tools

Point an MCP client at the stdio server; the tools reuse library validation,
quotas and sanitization (`render_html`, `render_text`, `generate_csv`,
`generate_markdown`, `generate_json`, `generate_jsonl`, `render_chart`,
`qr_code`, `validate_payload`, `payload_schema`, `lint_template`,
`inspect_pdf_structure`, `diff` (alias `diff_payloads`), `export_xlsx`,
`export_docx`, `write_parquet`).

```json
{
  "mcpServers": {
    "isis-report": {
      "command": "isis-report-mcp"
    }
  }
}
```

`validate_payload` validates a payload and returns a JSON summary (`valid`,
title/locale, per-table row/column counts, `summary` and `sections` counts);
`diff` (alias `diff_payloads`) compares two payload JSON strings (`format` defaults to `html`);
`inspect_pdf_structure` accepts in-memory `pdf_base64` bytes and `format`
`json`/`text`; tools report validation failures with `isError: true` and
`structuredContent.field`. `render_html` accepts optional `template_dir`/
`template_name` for trusted local custom templates plus `inline_css` and
`interactive`; invalid option types report `structuredContent.field`.

## Chart spec to SVG

`isis-report chart` renders any chart kind from a JSON file or stdin, with the
same escaping and validation as chart sections and the MCP tool.

```bash
isis-report chart chart.json -o chart.svg
printf '{"kind":"bar","labels":["A","B"],"values":[3,5]}' | isis-report chart - > chart.svg
```

## QR code SVG

`qr_code(value, scale=4, border=2, dark="#0A2F46", light="#ffffff", error="m")`
returns an inline SVG string; it needs the optional `[barcode]` extra (segno).
Invalid `value`/`scale`/`border`/`dark`/`light`/`error` options raise field-aware
errors. The CLI and MCP expose the same helper.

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

A missing `[barcode]` extra returns exit `2` / `isError: true` with the install
hint; invalid MCP arguments report `structuredContent.field`.

## Invoice (real-world case)

A typical invoice: header fields, line items, totals, notes and a print-ready
PDF. The same payload also exports to XLSX/CSV.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {
        "title": "Invoice #2026-001",
        "sub_title": "ACME Supplies",
        "locale": "en-US",
        "page": {"size": "A4", "orientation": "portrait"},
    },
    "layout": {
        "customer": {"label": "Customer"},
        "issued_at": {"label": "Issued", "format_mask": "date"},
        "items": {
            "$caption": "Items",
            "description": {"label": "Description"},
            "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"},
            "unit_price": {"label": "Unit price", "format_mask": "currency", "decimal": True},
            "amount": {"label": "Amount", "format_mask": "currency", "aggregate": "sum", "decimal": True},
        },
    },
    "data": [
        {
            "customer": "Contoso Ltd.",
            "issued_at": "2026-12-30",
            "items": [
                {"description": "Consulting", "qty": 8, "unit_price": 150.00, "amount": 1200.00},
                {"description": "Support plan", "qty": 1, "unit_price": 300.00, "amount": 300.00},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Bank statement (real-world case)

A statement with opening balance, movements and a running balance column.
Use `decimal: True` for money.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Bank statement", "sub_title": "December 2026", "locale": "en-US"},
    "layout": {
        "account": {"label": "Account"},
        "moves": {
            "date": {"label": "Date", "format_mask": "date"},
            "description": {"label": "Description"},
            "amount": {"label": "Amount", "format_mask": "currency", "decimal": True},
            "balance": {"label": "Balance", "format_mask": "currency", "running_balance": "amount", "decimal": True},
        },
    },
    "data": [
        {
            "account": "001-9",
            "moves": [
                {"date": "2026-12-01", "description": "Opening balance", "amount": 1000.00},
                {"date": "2026-12-10", "description": "Salary", "amount": 2500.00},
                {"date": "2026-12-15", "description": "Utilities", "amount": -320.45},
            ],
        }
    ],
}
generate_pdf(payload)
```

## Weekly board pack (real-world case)

A one-page management pack mixing KPIs, a table and charts with `sections`.
For a full runnable example see `examples/board_pack.py`.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Weekly board pack", "sub_title": "Operations", "locale": "en-US"},
    "sections": [
        {"type": "kpi", "title": "Highlights", "items": [
            {"label": "Revenue", "value": 42000, "format_mask": "currency"},
            {"label": "Orders", "value": 84, "format_mask": "int"},
            {"label": "Refund rate", "value": 0.024, "format_mask": "percent"},
        ]},
        {"type": "table", "title": "Revenue by region", "data": [
            {"region": "North", "revenue": 25000},
            {"region": "South", "revenue": 17000},
        ], "layout": {
            "region": {"label": "Region"},
            "revenue": {"label": "Revenue", "format_mask": "currency", "aggregate": "sum"},
        }},
        {"type": "chart", "title": "Orders by day", "chart": {
            "kind": "bar",
            "labels": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "values": [12, 18, 15, 20, 19],
        }},
        {"type": "text", "title": "Notes", "paragraphs": ["Refund rate remains below the 3% target."]},
    ],
}
generate_pdf(payload)
```

## Audit log (real-world case)

An audit/export view with filters, sorting and row highlighting for risky
events. The same payload can be validated in CI before distribution.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Audit log", "locale": "en-US"},
    "layout": {
        "events": {
            "$order_by": "-at",
            "$print_when": {"field": "status", "in": ["ok", "denied"]},
            "$row_rules": [{"field": "status", "equals": "denied", "background": "#FDECEC", "bold": True}],
            "at": {"label": "Time", "format_mask": "str"},
            "user": {"label": "User"},
            "action": {"label": "Action"},
            "status": {"label": "Status"},
            "ip": {"label": "IP"},
        }
    },
    "data": [
        {"events": [
            {"at": "2026-12-30 10:15:00", "user": "alice", "action": "export", "status": "ok", "ip": "10.0.0.1"},
            {"at": "2026-12-30 10:20:00", "user": "bob", "action": "login", "status": "denied", "ip": "10.0.0.9"},
            {"at": "2026-12-30 10:25:00", "user": "carol", "action": "delete", "status": "ignored", "ip": "10.0.0.3"},
        ]}
    ],
}
generate_pdf(payload)
```

## Compare two reports in CI

`isis-report diff` renders both payloads in the chosen output format and prints
a unified diff; exit code `0` means identical, `1` different and `2` invalid
input. Use `--context N` to tune diff context.

```bash
isis-report diff before.json after.json --format csv --context 3
isis-report diff before.json after.json --format text --locale en-US
```

## CI validation gate {#ci-validation-gate}

Run `isis-report validate` over a project, payload directory or file in CI with
`--json`: exit `0` means clean, `1` validation/template problems and `2` bad
usage or input. The JSON keeps `checked` and `problems` and adds one `summaries`
entry per payload with the consolidated report (`valid`, payload summary,
effective `limits`, `template` variables/unknown variables and `errors`). Pass
`--template-dir` and `--template-name` to validate a trusted custom template,
`--max-rows`/`--max-bytes` for operator quotas, or `--unlimited` to disable the
default caps; `validate` discovers JSON, JSONL, TOON, CSV, Markdown-table,
Excel (`.xlsx`/`.xlsm`, with `--sheet`), Parquet and XML files recursively
(Excel/Parquet need `[xlsx]`/`[arrow]`; XML keeps DOCTYPE/entity rejection).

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

The same consolidated report is available over MCP through `validate_payload`:
payload/quota failures return `isError: true` with `structuredContent.field`,
while template findings stay `isError: false` with `valid: false` and `errors`.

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

Use `isis-report diff` or MCP `diff_payloads` to compare rendered outputs in the
same gate.

## Inspect a PDF structure tree

`isis-report structure` prints the tagged structure roles, alt/actual text and
MCIDs as indented text or JSON; encrypted files take their password from an
environment variable so it never appears in argv.

```bash
isis-report structure report.pdf --json
PDF_PASSWORD=secret isis-report structure locked.pdf --password-env PDF_PASSWORD
```

## Lint a template before shipping

`isis-report lint` follows extends/include/import dependencies and reports the
variables a template reads plus unknown names. Exit code `1` signals unknown
variables; `--json` prints `{template, variables, unknown_variables}`.

```bash
isis-report lint templates/report.jinja --input payload.json
isis-report lint templates/report.jinja --input payload.json --json
```

The same checks are available from Python with `lint_template` and
`render_chart`.

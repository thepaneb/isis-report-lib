# Migrating from Python report libraries

This guide maps the usual building blocks of ReportLab, WeasyPrint and fpdf2
to `isis-report-lib`, so an existing report can move to one payload rendered
as PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, Parquet, DOCX or plain text.
Validate every port against real sample data and compare the generated PDF
with the legacy output before retiring the old code.

`isis-report-lib` never imports or runs the old library at runtime. Keep the
legacy generator until the new payload is accepted, then decommission it (see
the checklist below). For JRXML files, use the
[JasperReports migration guide](jasper-migration.md); for the full option list
see the [README](https://github.com/thepaneb/isis-report-lib#readme) and the
[first report tutorial](tutorials/first-report.md).

## Concept map

| Concept | ReportLab | WeasyPrint | fpdf2 | isis-report-lib |
| --- | --- | --- | --- | --- |
| Document / page | `SimpleDocTemplate`/`BaseDocTemplate`, `PageTemplate` | `HTML(...).write_pdf()` and `@page` | `FPDF()` + `add_page()` | payload `meta` (`page`, `title`, ...) plus `sections` or `layout` |
| Data table | `Table(data, colWidths=...)` + `TableStyle` | HTML `<table>` + CSS | `FPDF.table(data)` | `table` section or hierarchical `layout` + `data`; crosstabs via `crosstab` |
| Cell format / locale | `ParagraphStyle`, Python string formatting | Jinja/Python strings + CSS | `set_font`, `cell(..., align=...)`, Python formatting | field `format_mask` (`int`/`float`/`currency`/`date`/`time`/`datetime`/`percent`/`bool`/literal pattern), field `timezone` and `meta.locale` (Babel/CLDR) |
| Totals / aggregates | manual `sum()` rows | manual in template | manual loop | field `aggregate` (`sum`/`count`/`avg`/`min`/`max`/`median`/`distinct`, `decimal: true`), `running_balance` |
| Conditional styling | `TableStyle` commands | CSS classes/rules | manual cell styling | `cell_rules`, `$row_rules`, `color_scale`, `data_bar`, `meta.style` |
| Headers / footers | `onPage`/`onFirstPage` handlers | `@page` margin boxes and running elements | override `header()`/`footer()` | `meta.page` margins, `meta.footer`/`layout.$footer` (static text + optional formatted first-record field; PDF pages, DOCX section footers, XLSX print footers), `meta.title`/`sub_title`, custom Jinja [templates](how-to/custom-templates.md) |
| Images | `Image(path_or_flowable)` | `<img src=...>` | `image(path)` | `image` section or `meta.logo` with a data URI (`data:image/...;base64,...`) |
| Fonts | `TTFont` registration | `@font-face` | `add_font` | bundled font stack or `{% block head %}` data-URI `@font-face` with `--custom-font` |
| Charts | `Drawing` / custom graphics | external SVG/PNG | manual drawing | inline SVG `chart` sections (every kind) plus native Excel charts in XLSX |
| Links / TOC | `TableOfContents`, `Paragraph` links | HTML anchors | manual `link()` | `toc` section and section titles; PDF bookmarks in composed documents |
| PDF/A, PDF/UA, encryption | separate libraries/plugins | no built-in PDF/A | plugin/extension | opt-in `pdf_options` (`pdf_a`, `pdf_ua`, `pdf_ua2`, `encryption`, `attachments`, `metadata`); validate with veraPDF |
| Automation | `doc.build(story)` | Python API / CLI | `output()` | `generate_pdf`/`generate_xlsx` and friends, `Report` facade, CLI `isis-report generate`/batch, MCP server, GitHub Action, Docker |

## Before and after

### ReportLab

Before:

```python
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

doc = SimpleDocTemplate("orders.pdf")
style = getSampleStyleSheet()["Heading2"]
rows = [["Product", "Qty", "Total"], ["Pen", "2", "$20.00"], ["Book", "1", "$15.00"]]
table = Table(rows)
table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2F46")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]
    )
)
doc.build([Paragraph("Orders", style), Spacer(1, 12), table])
```

After:

```python
from pathlib import Path

from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Orders", "locale": "en-US"},
    "layout": {
        "product": {"label": "Product"},
        "qty": {"label": "Qty", "format_mask": "int"},
        "total": {"label": "Total", "format_mask": "currency"},
    },
    "data": [{"product": "Pen", "qty": 2, "total": 20}, {"product": "Book", "qty": 1, "total": 15}],
}
Path("orders.pdf").write_bytes(generate_pdf(payload))
```

### WeasyPrint

Before:

```python
from weasyprint import HTML

html = """
<h1>Orders</h1>
<table>
  <thead><tr><th>Product</th><th>Qty</th><th>Total</th></tr></thead>
  <tbody><tr><td>Pen</td><td>2</td><td>$20.00</td></tr></tbody>
</table>
"""
HTML(string=html).write_pdf("orders.pdf")
```

After, the same payload as above drives the PDF, and `render_html(payload)`
returns the intermediate HTML for preview or tests:

```python
from isis_report_lib import render_html

html = render_html(payload)  # no browser needed
```

If a WeasyPrint layout is mostly HTML/CSS, keep the markup as a custom Jinja
template and pass `template_dir=...` and `template_name=...` to `generate_pdf`;
the data mapping still comes from the payload.

### fpdf2

Before:

```python
from fpdf import FPDF

pdf = FPDF()
pdf.add_page()
pdf.set_font("Helvetica", size=12)
pdf.cell(0, 10, "Orders", new_x="LMARGIN", new_y="NEXT")
pdf.set_fill_color(10, 47, 70)
pdf.set_text_color(255, 255, 255)
pdf.cell(80, 10, "Product", fill=True)
pdf.cell(40, 10, "Qty", fill=True)
pdf.cell(40, 10, "Total", fill=True)
pdf.output("orders.pdf")
```

After, build the payload once and render every format from it:

```python
from pathlib import Path

from isis_report_lib import generate_csv, generate_pdf, generate_xlsx

Path("orders.pdf").write_bytes(generate_pdf(payload))
Path("orders.xlsx").write_bytes(generate_xlsx(payload))
Path("orders.csv").write_text(generate_csv(payload), encoding="utf-8")
```

## What does not map

- **Canvas coordinates and custom `Flowable` classes.** ReportLab `canvas` drawing,
  custom `Flowable` classes and fpdf2 cell-by-cell positioning become flow
  layout. Use `sections` for mixed content or a custom Jinja template for
  pixel-specific header/footer artwork.
- **Application code inside the document.** Python loops, helper functions and
  fpdf2 callbacks belong in the code that builds the payload; payload data is
  never executed. Templates are sandboxed Jinja.
- **WeasyPrint CSS Paged Media features.** Named pages, running elements and
  page counters do not have one-to-one payload options; `meta.page` covers
  format, orientation and margins, and a custom template can own the CSS.
  The default PDF backend is Chromium; the WeasyPrint backend is experimental
  and rejects several post-processing options.
- **Image paths and URLs.** The library never reads a path or fetches a URL from
  a payload. Load bytes in your application and pass a `data:image/png`,
  `jpeg`, `webp` or `gif` URI (2 MiB decoded max; SVG is rejected).
- **External fonts.** Registering a font file on the server becomes a data-URI
  `@font-face` in a template that extends `tabular.jinja`/`sections.jinja`
  through `{% block head %}`.
- **Signing semantics.** `sign_pdf`/`verify_pdf` produce an HMAC-SHA256 or
  Ed25519 origin/integrity seal, not a PAdES signature. PDF/A and PDF/UA are
  conformance markers, not certifications: validate them with veraPDF.
- **Runtime dependencies.** The old library is not imported by
  `isis-report-lib`; keep it only while you compare and roll back.

## Verify the migration

1. **Inventory** each report: inputs, outputs, schedule, consumers and whether
   it is still used. Retire dead reports instead of porting them.
2. **Capture sample data** (redacted real rows) as JSON or CSV and keep one
   legacy PDF per report as the baseline.
3. **Build one payload** and validate it with
   `isis-report validate payload.json --json` or
   `validate_payload_summary(payload)`.
4. **Render the new PDF** with `generate_pdf(payload)` or the CLI and compare
   it with the legacy output:

   ```bash
   python scripts/compare_migration_pdfs.py legacy/orders.pdf orders.pdf \
     --out .jev/orders-migration
   ```

   The helper always reports page counts and text similarity (using `pypdf`).
   When PyMuPDF and Pillow are installed from the dev/tooling extras, it also
   computes per-page pixel similarity and saves `page-N-side-by-side.png` and
   `page-N-diff.png` into `--out`, along with `migration-report.md`. Use
   `--report FILE` to write the Markdown report elsewhere or `--zoom` to tune
   rasterization. It is an acceptance aid, not a conformance gate or CI step.
5. **Review layout and content** with `isis-report inspect`, `isis-report
   structure` (tagged PDFs) and a visual check of the saved images. Intentional
   changes (new locale format, merged columns, extra totals) should be recorded
   before sign-off.
6. **Validate conformance** when needed: run `veraPDF` on the PDF/A or PDF/UA
   profiles you claim, and test encryption/password access and signing.
7. **Automate and decommission**: switch the schedule to the CLI, GitHub Action
   or Docker image, keep the legacy project archived read-only, then remove its
   drivers, dependencies and server once the new output is accepted.

For cross-payload comparisons within `isis-report-lib`, use
`isis-report diff` instead. See [How it compares](comparison.md) for choosing
between libraries, the [cookbook](how-to/cookbook.md) for ready payloads, the
[composed-documents guide](how-to/composed-documents.md) for charts and sections
and [Troubleshooting](how-to/troubleshooting.md) for common errors.

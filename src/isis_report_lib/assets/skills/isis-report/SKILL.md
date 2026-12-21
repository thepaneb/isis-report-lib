---
name: isis-report
description: Generate tabular reports (PDF, HTML, XLSX, CSV, Markdown, JSON, JSONL, Parquet, text) from Python payloads with isis-report-lib, including PDF/A, PDF/UA, Factur-X/ZUGFeRD, components.jinja macros and AES-256 options.
---

# isis-report-lib

Use this skill when a task needs a formatted document (or a spreadsheet/text
export) from tabular data.

## Quickstart

```python
from isis_report_lib import generate_pdf, generate_xlsx

payload = {
    "meta": {"title": "Sales", "locale": "en-US"},
    "layout": {
        "name": {"label": "Name"},
        "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"},
    },
    "data": [{"name": "Pen", "qty": 2}],
}
generate_pdf(payload)  # bytes (needs the [pdf] extra + Chromium)
generate_xlsx(payload)  # bytes (needs the [xlsx] extra)
```

Prefer the object facade for several exports:

```python
from isis_report_lib import Report

report = Report(payload)
report.render_html()
report.export_xlsx({"excel_table": True})
```

The CLI can scaffold a project and infer a starter payload from data:
`isis-report init my-report --from sales.csv --sample-rows 10` creates
`payload.json`, `templates/report.jinja` and `README.md`. `--from` accepts CSV,
Parquet, Excel, raw JSON rows, JSONL, Markdown tables and XML root children
(`--sheet` for Excel, `--delimiter` for CSV); full payload JSON is rejected.

CLI payload inputs: `.json`, `.jsonl`, `.toon`, `.csv`, `.md`/`.markdown`,
`.xlsx`/`.xlsm` (`--sheet`), `.parquet` and `.xml`, with `--input-format xlsx`
(or `parquet`/`xml`/...) to override extension detection. `generate`, `render`,
`serve`, `diff` and `validate` all accept them; batch `generate` and directory
`validate` discover them (XML keeps DOCTYPE/entity rejection and the byte cap;
Excel/Parquet need the `[xlsx]`/`[arrow]` extras and missing extras exit 2 with
the install hint).

DOCX export: `generate_docx`/`agenerate_docx` (and `..._from_toon`) accept
`docx_options={"reproducible": True}` for byte-stable output; `Report.export_docx`
takes the same options. DOCX applies `meta.style` and the theme/accent brand
color to headings, repeating table headers and summary rows, and maps field
`width` (`%` or `ch`) to Word column widths.

## Payload contract

- `meta`: title, sub_title, locale, direction, currency, theme, watermark, logo,
  limits, printed_at, page, footer.
- `layout` (hierarchical fields) or `sections` (composed documents), plus
  `data`.
- A field dict with child dicts is a group; the child leaves render as detail
  tables. Raw records without a layout render nothing.

## Templates and components

Custom templates layer over the bundled ones with `template_dir` /
`template_name` (CLI `--template-dir` / `--template-name`). The bundled
`components.jinja` ships reusable macros - imported macros receive their data
as arguments and do not see the caller context:

```jinja
{% from 'components.jinja' import cover, kpi_grid, signature_block, disclaimer %}
{{ cover('Annual report', subtitle='2026', company='ACME', lines=[('Period', 'FY26')]) }}
{{ kpi_grid([{'label': 'Revenue', 'value': 1234.5, 'format_mask': 'currency'}], fmt) }}
{{ signature_block('Gil Barboza', role='CFO', date='2026-12-17') }}
{{ disclaimer('Figures are unaudited.') }}
```

`cover(title, subtitle?, company?, logo?, lines?)`, `kpi_grid(items, fmt)`,
`signature_block(signer, role?, date?, note?)` and `disclaimer(text)` are
autoescaped; `fmt` is the report's locale-aware formatter.

## Masks and parameters

- `format_mask`: `str`, `int`, `float`, `percent`, `currency`, `date`, `time`,
  `datetime`, `bool`, `sparkline`, or a literal Babel pattern (`#,##0.00`,
  `MM/yy`, `HH:mm`, `HH:mm:ss` or combined date/time) with `rounding`.
- Field `timezone` (IANA name via stdlib `zoneinfo`) converts datetime values for
  temporal masks/patterns; naive datetimes are treated as UTC when converting.
- `aggregate` (`sum`/`count`/`avg`/`min`/`max`/`median`/`distinct`, `decimal: true`
  for exact money), `running_balance`, `cell_rules`, `$print_when`, `$order_by`,
  `$page_break`, `$caption`, `$row_rules`.
- `meta.footer` (or `layout.$footer` for tabular payloads) adds footer lines:
  a string or `{"text": "...\n...", "field": "field_name"}`; the field is read from
  the first record and formatted with its layout mask/options (`{value}` or
  `{field_name}` in `text` is replaced, otherwise appended). PDF renders it on
  every page; DOCX writes the resolved lines to section footers; XLSX writes
  them to the print footer.

## PDF options

`pdf_options={"pdf_ua": True}`, `{"pdf_ua2": True}`, `{"pdf_a": "2b"}`,
`{"attachments": [...]}`, `{"encryption": {...}}`, `{"metadata": {...}}`,
`{"reproducible": True}`. Builders: `PdfProfile().with_pdf_a("2b").to_dict()`.
CLI `isis-report generate` flags: `--pdf-a LEVEL`, `--pdf-ua`, `--pdf-ua-2`,
`--author`/`--subject`/`--keywords`, repeatable `--attach PATH`,
`--user-password-env VAR`/`--owner-password-env VAR` with `--permissions LIST`
(`all`/`none` or comma-separated `print`, `print_high_quality`, `modify`,
`copy`, `annotate`, `fill_forms`, `extract_text`, `assemble`), and
`--reproducible` (PDF/XLSX/DOCX). Encryption passwords come only from the named
environment variables, never argv or logs. Validate conformance with veraPDF -
markers are not certification.

Factur-X/ZUGFeRD hybrid invoices: `FacturX(xml, level="en16931",
file_name="factur-x.xml", version="1.0")` (levels `minimum`, `basic-wl`,
`basic`, `en16931` default and `extended`; fluent `with_level`/
`with_file_name`/`with_version`) or `pdf_options={"factur_x": ...}` (builder,
mapping or XML string) selects PDF/A-3b, embeds the application-supplied CII
XML as `factur-x.xml` with the `/Data` relationship and writes the FX XMP
extension schema (`DocumentType`/`DocumentFileName`/`Version`/
`ConformanceLevel`). `PdfProfile().with_factur_x(...)` selects PDF/A-3b too;
CLI `--factur-x FILE` and `--factur-x-level LEVEL` (PDF only). Other PDF/A
profiles and encryption are rejected, as are empty, oversized (> 8 MiB) or
`DOCTYPE`/`ENTITY` XML inputs. The library does not generate or schema-validate
the CII XML: the application owns it and must validate it with external
Factur-X tooling; validate the PDF/A-3b output with veraPDF.

## MCP server

`isis-report mcp` (or `isis-report-mcp`) serves the same contract over stdio
JSON-RPC for MCP clients: `render_html`, `render_text`, `generate_csv`,
`generate_markdown`, `generate_json`, `generate_jsonl`, `render_chart`,
`qr_code`, `validate_payload`, `payload_schema`, `lint_template`,
`inspect_pdf_structure`, `diff` (alias `diff_payloads`), `export_xlsx`,
`export_docx` (base64 `.docx`, needs `[docx]`) and `write_parquet`. Payloads
keep the same validation, quotas and sanitization; no network or PDF tool is
exposed. `render_html` also accepts optional `template_dir` and `template_name`
for trusted local custom Jinja templates plus `inline_css` (email HTML,
`[email]` extra) and `interactive` (sort/filter script, HTML only); lint or
validate the template first and keep template paths as tool arguments, never
inside the payload.

## QR codes

`qr_code(value, scale=4, border=2, dark="#0A2F46", light="#ffffff", error="m")`
returns an inline SVG string (needs the optional `[barcode]` extra/segno;
invalid `value`/`scale`/`border`/`dark`/`light`/`error` options raise field-aware
errors). CLI: `isis-report qr VALUE [--scale N] [--border N] [--dark COLOR]
[--light COLOR] [--error l|m|q|h] [-o FILE]` (alias `barcode`; `VALUE=-` reads
the value from stdin). MCP: `qr_code` takes `value` and the same optional
fields and returns SVG text; a missing extra returns a tool error with the
install hint. The SVG is plain text (emit it unescaped in your own template).

## Inspecting and validating

- Call `validate_payload` before rendering to get one consolidated JSON report
  (`valid`, payload summary, effective `limits`, template `variables`/
  `unknown_variables` and `errors`) without touching a browser or the network.
  Pass optional `template_name`, `template_dir` (trusted local configuration),
  `max_rows` and `max_bytes` to lint the selected template and enforce quotas;
  template findings return `valid: false` with `isError: false`, while payload
  and quota failures stay tool errors. In Python use
  `validate_project_summary(payload, template_name=..., template_dir=...,
  limits=...)`; CLI `isis-report validate --template-dir ... --template-name
  ... --max-rows ... --max-bytes ... --unlimited --json` keeps
  `checked`/`problems` and embeds the consolidated report in each `summaries`
  entry (exit 0 clean, 1 problems, 2 bad input). For a CI gate recipe see
  `docs/how-to/cookbook.md#ci-validation-gate`.
- `payload_schema` returns the JSON Schema; the `isis-report://skill` and
  `isis-report://payload-schema` MCP resources expose the same contract.
- `lint_template` checks custom Jinja templates for unknown variables against
  the rendering context; pass `template_dir` and optional `payload` metadata.
- `inspect_pdf_structure` takes in-memory `pdf_base64` bytes (optional
  `password`, `format` `json`/`text`) and returns the tagged PDF structure tree;
  never pass file paths or URLs.
- `diff` (alias `diff_payloads`) compares two payload JSON strings in `html`,
  `csv`, `text`, `markdown`, `json` or `jsonl` and returns a unified diff or
  `identical`; both report failures with `isError: true` and
  `structuredContent.field`. CLI `isis-report diff` exposes the same comparison.
- `isis-report migrate jrxml report.jrxml [-o payload.json] [--json]` safely
  scans a JRXML report into a starter payload plus an inventory of manual
  porting work (scriptlets, subreports, charts, crosstabs, barcodes, images,
  parameters, queries, complex expressions and absolute layout). It rejects
  `DOCTYPE`/`ENTITY` declarations before parsing and never evaluates Java
  expressions; feed the starter payload to `validate_payload` / `validate`.

## Security rules

- Payload data is untrusted: never put paths, URLs, passwords or keys in it.
  Images are data URIs only.
- Passwords and signing keys come from configuration; never log them. CLI
  encryption reads passwords only from environment variables named by
  `--user-password-env`/`--owner-password-env`, never argv.
- Quotas are on by default (1M records / 64 MiB); `check_quotas(payload)` fails
  early.

## Pitfalls

- WeasyPrint rejects RTL documents and the PDF post-processing options,
  including Factur-X.
- Encrypt before signing: `sign_pdf` seals the final bytes, and `verify_pdf`
  needs no password.
- Factur-X requires PDF/A-3b and rejects encryption; the application supplies
  the CII XML (not generated or schema-validated by this library).
- Validate the PDF/A and PDF/UA output with veraPDF before claiming conformance.

More copy-paste recipes live in the project cookbook: a
[CI validation gate](https://thepaneb.github.io/isis-report-lib/how-to/cookbook/#ci-validation-gate)
and a
[Factur-X hybrid invoice](https://thepaneb.github.io/isis-report-lib/how-to/cookbook/#factur-x-hybrid-invoice).

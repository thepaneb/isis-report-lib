---
name: isis-report
description: Generate tabular reports (PDF, HTML, XLSX, CSV, Markdown, JSON, JSONL, Parquet, text) from Python payloads with isis-report-lib, including PDF/A, PDF/UA and AES-256 options.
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

## Payload contract

- `meta`: title, sub_title, locale, direction, currency, theme, watermark, logo,
  limits, printed_at, page.
- `layout` (hierarchical fields) or `sections` (composed documents), plus
  `data`.
- A field dict with child dicts is a group; the child leaves render as detail
  tables. Raw records without a layout render nothing.

## Masks and parameters

- `format_mask`: `str`, `int`, `float`, `percent`, `currency`, `date`, `bool`,
  `sparkline`, or a literal Babel pattern (`#,##0.00`, `MM/yy`) with `rounding`.
- `aggregate` (`sum`/`count`/`avg`/`min`/`max`/`median`/`distinct`, `decimal: true`
  for exact money), `running_balance`, `cell_rules`, `$print_when`, `$order_by`,
  `$page_break`, `$caption`, `$row_rules`.

## PDF options

`pdf_options={"pdf_ua": True}`, `{"pdf_ua2": True}`, `{"pdf_a": "2b"}`,
`{"attachments": [...]}`, `{"encryption": {...}}`, `{"metadata": {...}}`,
`{"reproducible": True}`. Builders: `PdfProfile().with_pdf_a("2b").to_dict()`.
Validate conformance with veraPDF - markers are not certification.

## MCP server

`isis-report mcp` (or `isis-report-mcp`) serves the same contract over stdio
JSON-RPC for MCP clients: `render_html`, `render_text`, `generate_csv`,
`generate_markdown`, `generate_json`, `generate_jsonl`, `render_chart`,
`validate_payload`, `payload_schema`, `lint_template`, `inspect_pdf_structure`,
`diff` (alias `diff_payloads`), `export_xlsx` and `write_parquet`. Payloads keep
the same validation, quotas and sanitization; no network or PDF tool is exposed.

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
  ... --max-rows ... --max-bytes ... --json` keeps `checked`/`problems` and
  embeds the consolidated report in each `summaries` entry.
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
  `structuredContent.field`.

## Security rules

- Payload data is untrusted: never put paths, URLs, passwords or keys in it.
  Images are data URIs only.
- Passwords and signing keys come from configuration; never log them.
- Quotas are on by default (1M records / 64 MiB); `check_quotas(payload)` fails
  early.

## Pitfalls

- WeasyPrint rejects RTL documents and the PDF post-processing options.
- Encrypt before signing: `sign_pdf` seals the final bytes, and `verify_pdf`
  needs no password.
- Validate the PDF/A and PDF/UA output with veraPDF before claiming conformance.

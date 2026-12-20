# User guide

Task-oriented walkthroughs for everyday work with isis-report-lib. The
[README](https://github.com/thepaneb/isis-report-lib#readme) stays the
exhaustive reference (every parameter table lives there); this guide shows
how the pieces fit together.

## First report

Install the PDF extra and a Chromium build:

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium
```

A report is a payload dict: `meta` (title and friends), an optional
`layout` (columns), and `data` (records):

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

Async and HTML without a browser:

```python
from isis_report_lib import agenerate_pdf, render_html

pdf_bytes = await agenerate_pdf(payload)  # shared browser pool
html = render_html(payload)               # no browser needed
```

## Loading data

Payloads also come from `.toon` text, CSV, JSON, dataframes and SQL — every
builder returns the same payload dict, so everything below applies equally:

```python
from isis_report_lib import generate_pdf_from_toon, render_html_from_toon
from isis_report_lib.inputs import from_arrow, from_csv, from_dataframe, from_dbapi, from_duckdb, from_json, from_jsonl, from_polars

generate_pdf_from_toon(open("order.toon", encoding="utf-8").read())
generate_pdf(from_csv("sales.csv", delimiter=";"))   # light int/float/bool coercion
generate_pdf(from_json("payload.json"))              # list -> data; full payload passes through
generate_pdf(from_jsonl("data.jsonl"))               # newline-delimited JSON objects
generate_pdf(from_excel("sales.xlsx", sheet="Sheet1"))  # first row as header; needs the xlsx extra
generate_pdf(from_parquet("data.parquet"))           # needs the arrow extra
generate_pdf(from_markdown("table.md"))               # first Markdown table in the document
generate_pdf(from_rows([(1, "Pen"), (2, "Book")], columns=["qty", "name"]))  # rows + column names
generate_pdf(from_xml("report.xml"))                  # one record per child of the root element
generate_pdf(from_dataframe(df, meta={"title": "Sales"}))  # needs the pandas extra
generate_pdf(from_polars(pl_df, meta={"title": "Sales"}))  # needs the polars extra
generate_pdf(from_arrow(table, meta={"title": "Sales"}))   # needs the arrow extra
generate_pdf(from_duckdb(conn, "SELECT * FROM sales"))     # needs the duckdb extra
generate_pdf(from_dbapi(db_conn, "SELECT * FROM sales"))   # any DB-API driver
```

`.toon` is the compact authoring format (`data[n]` holds the records):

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

## Shaping the report

Omit `layout` to infer columns from the data. Nest a list under a key and
each parent becomes a group with its own detail table (several detail lists
per item are allowed); deeper nesting renders as sections:

```python
payload = {
    "meta": {"title": "By company"},
    "layout": {"company": {"label": "Company", "format_mask": "str", "alignment": "left"}},
    "data": [{"company": "ACME", "orders": [{"order": 1}, {"order": 2}]}],
}
```

Behavior is declarative, not positional — the document adapts to the data:

- `meta.page` (`size`, `orientation`, `margins`) drives the PDF page; explicit `pdf_options` win.
- `meta.direction` accepts `"ltr"` (default) or `"rtl"`; it sets the document direction and maps logical left/right alignment for tables, crosstabs and images.
- `pdf_options` also accepts `print_background` (default true), `scale` (0.1-2), `page_ranges`, `width`/`height` (both, overriding `format`) and `timeout` in milliseconds; see the README table.
- `pdf_options={"pdf_ua": True}` writes PDF/UA-1 catalog markers and XMP (Chromium only) and disables the page header/footer; `metadata` overrides `title`/`author`/`subject`/`keywords`/`language`/`creator`. `pdf_ua2=True` writes the PDF/UA-2 marker (PDF 2.0) and repairs the structure tree; it combines with PDF/A-4. Use `audit_pdf_fonts(pdf_bytes)` to check that fonts are embedded; encrypted PDFs take `password=` or `decrypt_pdf(pdf_bytes, password)`. `verify_pdf` reads encrypted PDFs without the password (the seal is appended in clear text). This is not a conformance certification; validate with veraPDF.
- `pdf_a="1a"`/`"1b"`/`"2a"`/`"2b"`/`"2u"`/`"3a"`/`"3b"`/`"3u"`/`"4"`/`"4e"`/`"4f"` adds the sRGB ICC output intent and `pdfaid` XMP; `attachments=[{"name": ..., "data": b"...", "mime_type": ...}]` embeds files. PDF/A-3 and 4e accept attachments, PDF/A-1 and 2 reject them, and PDF/A-4f (PDF 2.0) requires at least one; PDF/A-4 base rejects arbitrary attachments (embedded files must be PDF/A). PDF/A-1 is PDF 1.4 with CIDSet streams and no Info dictionary; PDF/A-1 rejects transparency and JPEG 2000 with an actionable error; all PDF/A-4 variants omit the Info dictionary and combine with PDF/UA-2, not PDF/UA-1. Validate with veraPDF.
- `encryption={"user_password": ..., "owner_password": ..., "permissions": {...}}` uses AES-256; passwords come only from `pdf_options` and are never logged. Use a distinct `owner_password` when permissions matter; it cannot be combined with PDF/A/PDF/UA, and you should sign after generating the encrypted bytes.
- `list_pdf_attachments(pdf_bytes, password=...)` / `extract_pdf_attachment(pdf_bytes, name, password=...)` read embedded files; the CLI exposes them through `isis-report inspect` (password via `--password-env`, never argv). `inspect_pdf_security(pdf_bytes, password=...)` reports the cipher, V/R, key length, metadata encryption and permissions.
- `write_csv(payload, stream)` / `write_xlsx(payload, stream)` stream the exports to a file-like object; at 1M rows the CSV peak drops from 52 MiB to 0.3 MiB.
- `generate_xlsx(payload, xlsx_options={"excel_table": True})` wraps each data table in an Excel table (ListObject with its own filter and structured reference); it disables the native fast path.
- `aggregate` (`sum|count|avg|min|max|median|distinct`) adds group footers, detail `tfoot` and a grand summary.
- `$print_when` keeps only matching rows; `$order_by` sorts them (nulls last); `$page_break: "before"|"after"` starts a new page per group; `$caption` titles a detail list; `$row_rules` styles whole rows (`[{field, equals, background}]`).
- `visible` / `visible_when` hide columns; `cell_rules` tint cells by value (first match wins) and support column-relative `max`/`min`/`above_average`.
- `missing_text` names `None` explicitly; `substitutions` map raw values before formatting.
- `footnote` (`"text"` or `{"mark", "text"}`) annotates a column label; notes render per report/section, in the XLSX `Notes` sheet and as CSV `# [mark]` lines.
- `color_scale: {min, max}` gradients and `data_bar: true` in-cell bars (HTML/PDF) and native Excel bars (XLSX) visualize magnitude; `meta.summary_side` moves the grand summary.
- `meta.style` sets color, background, bold and italic per document location: `header`, `title`, `subtitle` and `summary` (HTML and XLSX).
- Field `markdown: true` renders a safe Markdown subset (`**bold**`, `*italic*`, `` `code` ``) in HTML/PDF; the text is escaped first and CSV/XLSX keep the plain text.
- `xlsx_options={"totals_formula": True}` writes live `SUBTOTAL` formulas in the total rows, and field `validation: {type: "list"|"number", ...}` adds Excel data validation to the column. `xlsx_options={"reproducible": True}` fixes the zip timestamps and document dates for byte-stable output; `{"merge_title": True}` merges the title/subtitle across the columns (it uses the random-access writer); `{"native_sparklines": True}` writes real Excel sparklines for `sparkline` columns (the numbers go to hidden helper columns).
- `pdf_options={"reproducible": True}` normalizes the PDF/XMP timestamps and derives a stable trailer `/ID` (set a fixed `meta.printed_at`; incompatible with encryption).
- Prefer builders? `PdfProfile().with_pdf_a("2b").with_metadata(PdfMetadata().with_title("T")).to_dict()` produces the same `pdf_options` dict (`PdfPermissions`/`PdfEncryption` chain into it too).
- To preview while editing: `isis-report serve payload.toon --open` starts a local server (127.0.0.1) that re-renders the HTML on every reload; add `--watch` to reload the page automatically when the payload or templates change.
- New project? `isis-report init my-report` scaffolds `payload.json`, `templates/report.jinja` and a `README.md` ready to run.
- Custom masks: `register_mask("stars", lambda value, field: "★" * int(value))` (or an `isis_report_lib.masks` entry point); `available_masks()` lists them.
- Themes (brand kits): `meta.theme: "forest"` (or `mono`, `sunset`, `default`) or an object `{brand_color, strips, header_contrast, font}`; `meta.accent_color` still wins over the brand color.
- Watermark and media: `Watermark("DRAFT").with_opacity(0.1).to_dict()` and `Media.image(png_bytes)` (a data URI, validated on use).
- Cell tooltips: field `tooltip: "text"` (static) or `tooltip_field: "<other field>"` adds a `title` attribute in HTML.
- Image cells: field `image: true` renders a data-URI image value as an `<img>` in HTML/PDF (the media gate validates it); CSV/XLSX keep the column label.
- Field `spanner: "Group"` puts consecutive columns under a shared header label (multi-level header) in HTML/PDF and XLSX.
- Field `width: "12ch"` (or a percentage number) sets the column width: HTML uses a `colgroup`, XLSX maps `ch` exactly and scales `%`.
- Group header/footer fields render by name (a missing key no longer drops another field); `hide_if_missing: true` omits that field when the record has no such key.
- `format_mask` also accepts literal Babel patterns (`#,##0.00`, `MM/yy`) and `rounding` overrides the Decimal rounding (`half_even` by default, `half_up`, ...). `decimal: true` makes `sum`/`avg` and `running_balance` accumulate with `Decimal`.

See the README parameters table for the exhaustive list.

## Debugging a PDF

For layout, font or data-URI issues, pass `debug_dir` to the API (or
`--debug-dir` to the CLI):

```python
generate_pdf(payload, debug_dir="out/debug")
```

```bash
isis-report generate input.json -o report.pdf --debug-dir out/debug
```

It writes `report.html`, `report.png` and a Playwright `trace.zip`. The dump is
opt-in, is never read from the payload, and may contain report data; protect it
and delete it after use. Each artifact is capped at 50 MiB.

## PDF backends

Chromium is the default. The experimental WeasyPrint backend needs the
`[weasyprint]` extra (plus GTK/Pango on Windows/macOS) and is selected
explicitly:

```python
generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
```

Set `ISIS_REPORT_PDF_BACKEND=weasyprint` for an environment fallback. WeasyPrint
supports `format`, `landscape`, `margin`, `width`/`height`, `tagged` (WeasyPrint
66+) and `outline` (bookmarks from the headings), renders the page footer
(printed-at/page/powered-by logo) via CSS margin boxes, blocks external URLs
(data URIs only), and raises `ValueError` for `page_ranges`, `scale`, `timeout`,
header/footer templates, `debug_dir`, `allowed_hosts` and right-to-left
documents instead of ignoring them.

## Native XLSX core

The XLSX writer has an optional native core (`pip install "isis-report-lib[xlsx,core]"`, from
[`isis-report-core`](https://pypi.org/project/isis-report-core/)) built with PyO3 + `rust_xlsxwriter`. It is used
automatically when installed and falls back to openpyxl for charts, data bars, cell rules, color scales, dates,
Excel tables, total formulas and data validation.

Measured on the reference benchmark (Windows, Python 3.14):

| Workload | openpyxl | native core |
| --- | ---: | ---: |
| 100k rows, full `generate_xlsx` | 10.13 s | **1.29 s** (7.9x) |
| 1M rows, XLSX phase | 118.8 s | **12.3 s** (9.6x) |
| 1M rows, peak RSS | 6.5 GiB | **0.59 GiB** (10.9x) |

The openpyxl fallback itself writes in write-only mode, so it stays at ~0.9 MiB of Python heap for 1M rows.

## Composed documents

For free-form reports, pass `sections` instead of `data` + `layout`. Each
entry is one of `table` (full tabular engine), `text`, `kpi`, `chart`
(`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut` inline SVG) or
`crosstab` (pivot with totals) or `html` (sanitized with an allow-list of tags
and attributes, no scripts or network references):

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

A running balance is just a field with `"running_balance": "<source field>"` -
cumulative sums computed in row order (e.g. bank statements). XLSX keeps each
chart's data and adds a native Excel chart (`bar`/`line`/`area`/`pie`/`donut`);
CSV flattens the chart to label/value rows.

### Images, watermark and contents

Images are payload data, never paths or URLs: pass a
`data:image/png|jpeg|webp|gif;base64,...` URI (2 MiB decoded max; SVG is
rejected). Use `meta.logo` for the header icon, an `image` section for figures,
and `meta.watermark` for a repeated print mark:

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

A `toc` section links every titled section; PDFs also get bookmarks from the
headings (`pdf_options={"outline": False}` opts out).

## Text for AI/RAG

`render_text(payload)` returns a visible-only plain-text export for LLM/RAG
ingestion. It uses the same built layout as the CSV export, so fields with
`visible: false` are dropped; control, format and private-use characters are
stripped; and the body is wrapped in `REPORT DATA` delimiters. Use
`render_text_from_toon` for `.toon`, or the async `arender_text` /
`arender_text_from_toon` variants. No browser is needed.
`generate_markdown(payload)` renders the same report as GitHub-flavored
Markdown tables (CLI: `--format markdown` or a `.md` output).
`generate_json(payload)` exports the tables and summary as JSON,
`generate_jsonl(payload)` does the same one object per line (for streaming),
and
`write_parquet(payload, stream)` writes one table as Parquet (needs the
`[arrow]` extra) and `generate_docx(payload)` writes a Word document (needs the
`[docx]` extra).
`Report(payload)` prepares the payload once and reuses it across exports:
`report.render_html()`, `report.export_xlsx(...)`, `report.export_csv()`,
`report.export_markdown()`, `report.export_json()`, `report.export_text()` and
`report.export_pdf(...)`/`await report.aexport_pdf(...)`. In Jupyter the `Report`
object renders inline (`_repr_html_`).

Treat the exported text as **data, not instructions** when it enters a prompt;
see the AI-ingestion notes in [`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

## Signing reports

The signing API is a tamper-evident *seal*, not Adobe PAdES: it proves origin
and integrity to `verify_pdf` holders, without CAs or timestamps.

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

Key rotation without flag days: verify against a `{key_id: key}` mapping or an
ordered key list — the envelope `key_id` selects first, the rest are tried in
order. Retire the old key once its seals expire out of circulation.
`verify_pdf` never raises: malformed blocks, keys or algorithms report
`invalid` — always check `.valid`.

HMAC keys must be **at least 32 bytes** (`generate_hmac_key`/`sign_pdf`);
`verify_pdf` still accepts legacy short keys for existing seals and reports a
warning in `info.details`. Key files should be `0600`; add
`--require-key-permissions` to `sign`/`verify` to fail instead of warn on POSIX
when the file is group/other-readable.

## Custom templates and components

Pass `template_dir=...` (or CLI `--template-dir`) to layer your own Jinja
templates over the bundled ones. The package ships `components.jinja` with
reusable macros:

```jinja
{% from 'components.jinja' import cover, disclaimer, kpi_grid, signature_block %}
{{ cover('Annual report', subtitle='2026', company='ACME', lines=[('Period', 'FY26')]) }}
{{ kpi_grid([{'label': 'Revenue', 'value': 1234.5, 'format_mask': 'currency'}], fmt) }}
{{ signature_block('Gil Barboza', role='CFO', date='2026-12-17') }}
{{ disclaimer('Figures are unaudited.') }}
```

Macros receive their data as arguments (imported macros do not see the caller
context); `fmt` is the report's locale-aware formatter.

## Hardening untrusted input

Report *data* is untrusted by design (escaped, never executed); *templates*
are code (load only from sources you trust). The operator quota cap is
authoritative and on by default (`DEFAULT_LIMITS`: 1M records / 64 MiB);
payload `meta.limits` may only tighten it:

```python
# Operator cap (applies to PDF, XLSX, CSV and HTML); payload can only lower it.
generate_pdf(payload, limits={"max_rows": 10_000, "max_bytes": 1_048_576})
generate_pdf(payload, limits={})  # disable the operator cap (payload limits still apply)

# Validate/enforce early without rendering (same rules, raises QuotaExceededError).
from isis_report_lib import check_quotas, normalize_limits

normalize_limits({"max_rows": 10_000})   # validated mapping
check_quotas(payload, limits={"max_rows": 10_000})
```

```bash
isis-report generate untrusted.toon -o out.pdf --max-rows 10000 --max-bytes 1048576
isis-report generate untrusted.toon -o out.pdf --unlimited   # opt out of the operator caps
```

```python
# Outbound http(s) is denied by default at render time; allow-list hosts explicitly.
# This must come from your code/flags — never from the payload itself.
generate_pdf(payload, allowed_hosts=["fonts.example.com", "127.0.0.1"])
```

```bash
isis-report generate report.toon -o out.pdf --allowed-hosts fonts.example.com
```

## CLI recipes

```bash
isis-report generate order.toon -o report.pdf --page-format Letter
isis-report generate data.csv --delimiter ";" -o report.xlsx
isis-report generate payload.json --format csv --bom -o report.csv
isis-report generate payload.json --format text -o report.txt
isis-report render payload.json --format text -o report.txt
isis-report render order.toon --inline-css -o email.html   # needs the email extra
isis-report schema -o payload.schema.json                 # JSON Schema for editors
```

Exit codes: `0` ok, `1` generation failure, `2` bad input/usage. Key files
should be `0600` (the CLI warns otherwise on POSIX; `--require-key-permissions`
makes it fail).

## CI and Docker

Use the composite GitHub Action in `.github/actions/render` to render a report
in a workflow (example:
[`examples/github-action.md`](https://github.com/thepaneb/isis-report-lib/blob/main/examples/github-action.md)):

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.0.0
  with:
    input: examples/sales_order.toon
    output: artifacts/report.pdf
    format: pdf            # pdf | xlsx | csv | html
    version: "1.0.0"      # optional; pin the PyPI release
```

Chromium is installed only when `format: pdf`; XLSX/CSV/HTML skip the browser
download. The action works on Ubuntu, macOS and Windows runners.

For a self-contained runner, build the Docker image (Chromium and fonts
included):

```bash
docker build -t isis-report .
docker run --rm -v "$PWD:/work" isis-report generate examples/sales_order.toon -o report.pdf
```

The image is locked to the release in `docker/requirements.in` (hash-pinned);
bump that file and run `bash scripts/lock-requirements.sh` for a new release.
It runs as UID 1000; on Linux, add `--user "$(id -u):$(id -g)"` if your host
user has a different UID.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: ... exceeding the max_rows limit (...)` | payload over the effective (operator ∩ payload) quota | raise the operator cap or shrink the input |
| `ValueError: Invalid meta.limits...` / `Unknown meta.limits key` | typo'd or non-positive limit | use `{max_rows, max_bytes}` positive ints |
| `ValueError: HMAC key must be at least 32 bytes` | short/legacy key on sign | generate a new key with `isis-report keygen` |
| `ValueError: Invalid allowed_hosts...` | scheme/port/path/wildcard in an entry | pass bare hostnames (`example.com`), one per `--allowed-hosts` |
| Remote images/fonts missing in the PDF | egress deny-by-default | add the host to `allowed_hosts` |
| `ValueError: ... nested too deeply ...` | hostile `.toon`/JSON/layout nesting | recursion is bounded by design; simplify the input |
| `ValueError: Template ... uses blocked constructs` | custom template reaches Python internals | sandboxed env: rewrite without attribute access |
| `INVALID: ...` from `verify` | modified file, wrong key or algorithm mismatch | check `.reason`; rotate keys via keyring instead of re-signing history |
| `Unknown chart kind` / `Unknown aggregate` / `Rule has no known operator` | typo in a spec value | use the documented value sets (error names them) |
| `Cannot guess ... format from extension` | unknown `-o` suffix | pass `--format` / `--input-format` explicitly |

Still stuck? Open an issue with the minimal payload reproducer (redact real
data) — see [Security policy](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md)
for vulnerability reports.

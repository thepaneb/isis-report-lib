<p align="center">
  <img src="https://thepaneb.github.io/isis-report-lib/assets/logo-tile.svg" alt="isis-report-lib logo" width="96">
</p>

# isis-report-lib

[![CI](https://github.com/thepaneb/isis-report-lib/actions/workflows/ci.yml/badge.svg)](https://github.com/thepaneb/isis-report-lib/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/isis-report-lib.svg)](https://pypi.org/project/isis-report-lib/)
[![Python](https://img.shields.io/pypi/pyversions/isis-report-lib.svg)](https://pypi.org/project/isis-report-lib/)
[![Wiki](https://img.shields.io/badge/docs-wiki-blue)](https://github.com/thepaneb/isis-report-lib/wiki)
[![Docs](https://img.shields.io/badge/docs-zensical-blue)](https://thepaneb.github.io/isis-report-lib/)
[![ASVS](https://img.shields.io/badge/ASVS-4.0.3%20mapped-blue)](docs/ASVS.md)
[![pip-audit](https://img.shields.io/badge/pip--audit-gated%20in%20CI-green)](.github/workflows/ci.yml)
[![Semgrep](https://img.shields.io/badge/semgrep-gated%20in%20CI-green)](.github/workflows/semgrep.yml)
[![Security](https://img.shields.io/badge/security-policy-blue)](SECURITY.md)
[![Support](https://img.shields.io/badge/support-policy-blue)](SUPPORT.md)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/thepaneb/isis-report-lib/badge)](https://scorecard.dev/viewer/?uri=github.com/thepaneb/isis-report-lib)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17047/badge)](https://www.bestpractices.dev/projects/17047)
[![codecov](https://codecov.io/gh/thepaneb/isis-report-lib/graph/badge.svg)](https://codecov.io/gh/thepaneb/isis-report-lib)

---

Python library for **tabular PDF reports** with customizable hierarchical layouts — extracted from the [isis_report](https://github.com/thepaneb/isis_report) PoC (Robyn microservice), without the server.

[![Board pack: a paginated PDF report with KPI cards, a table and charts](https://thepaneb.github.io/isis-report-lib/assets/gallery/board-pack.png)](https://thepaneb.github.io/isis-report-lib/gallery/)

One payload, four document outputs (+ plain text for AI/RAG):

| Output | What you get |
|---|---|
| **PDF** | print-ready pages, bookmarks, watermark and page numbers |
| **HTML** | the same layout, no browser |
| **XLSX** | one sheet per table, plus native Excel charts |
| **CSV** | flattened sections with a UTF-8 BOM |

`render_text` adds the same content as a visible-only, sanitized plain-text export for LLM/RAG.

**Landing page:** <https://thepaneb.github.io/isis-report-lib/>

**See real outputs:** <https://thepaneb.github.io/isis-report-lib/gallery/> ·
**How it compares:** <https://thepaneb.github.io/isis-report-lib/comparison/> ·
**Migration hub:** <https://thepaneb.github.io/isis-report-lib/migration/> (JasperReports, ReportLab/WeasyPrint/fpdf2, Styler/Great Tables, Rust)
**API reference:** <https://thepaneb.github.io/isis-report-lib/api/>

**5-minute demo:** [demo/](https://github.com/thepaneb/isis-report-lib/tree/main/demo) — one payload, four outputs.

- Input: `dict`/`ReportPayload` (`meta` + optional `layout` + `data`), **`.toon`**, JSONL, CSV or Markdown tables; `from_dataframe`/`from_polars`/`from_arrow`/`from_duckdb`/`from_dbapi` add pandas/Polars/Arrow/DuckDB/DB-API input
- Rendering: Jinja2 (templates bundled in the package)
- RTL: `meta.direction="rtl"` flips the document direction and logical table alignment (default `ltr`)
- PDF: optional Playwright (Chromium) via the `[pdf]` extra
- API: synchronous (`generate_pdf`) + asynchronous (`agenerate_pdf`)

## Installation

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium   # required to generate PDFs
```

> After upgrading `playwright`, reinstall the browser (`playwright install chromium`):
> each Playwright version pins a specific Chromium build.

HTML, CSV and text exports do not need Playwright; install the base package
for those. XLSX uses the `[xlsx]` extra and also needs no browser:

```bash
pip install isis-report-lib
pip install "isis-report-lib[xlsx]"
pip install "isis-report-lib[pandas]"   # DataFrame input
pip install "isis-report-lib[polars]"   # Polars DataFrame input
pip install "isis-report-lib[arrow]"    # PyArrow Table input
pip install "isis-report-lib[duckdb]"   # DuckDB query input
pip install "isis-report-lib[barcode]"  # QR code helper (segno)
pip install "isis-report-lib[docx]"     # Word (.docx) output
```

Dev:

```bash
pip install -e ".[dev]"
```

## Quickstart

```python
from isis_report_lib import generate_pdf, generate_pdf_from_toon, render_html

payload = {
    "meta": {"title": "Sales Order", "sub_title": "2024", "mode": "exact"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
        },
    },
    "data": [{"company": "ACME", "orders": [{"order": 750, "total": 4000}]}],
}

pdf_bytes = generate_pdf(payload)
open("report.pdf", "wb").write(pdf_bytes)

# Without Playwright: just the intermediate HTML
html = render_html(payload)

# From .toon
toon = open("examples/sales_order.toon", encoding="utf-8").read()
open("report_toon.pdf", "wb").write(generate_pdf_from_toon(toon))
```

Async:

```python
from isis_report_lib import agenerate_pdf, agenerate_pdf_from_toon

pdf = await agenerate_pdf(payload)
pdf = await agenerate_pdf_from_toon(toon_text)
```

## CLI

```bash
# Scaffold a starter project (payload, template, README)
isis-report init my-report
isis-report init sales --from sales.csv --sample-rows 10   # infer payload from CSV/Parquet/Excel/JSON/JSONL/Markdown/XML
isis-report init ledger --from ledger.xlsx --sheet Orders   # needs [xlsx] for Excel, [arrow] for Parquet
isis-report init orders --from orders.xml

# PDF from .toon, .json, .jsonl, .csv, Markdown tables, Excel, Parquet or XML (format guessed from extension)
isis-report generate examples/sales_order.toon -o report.pdf
isis-report generate payload.json --page-format Letter
isis-report generate data.csv --delimiter ";" -o report.pdf
isis-report generate data.jsonl -o report.pdf
isis-report generate table.md -o report.pdf
isis-report generate table.txt --input-format markdown -o report.pdf
isis-report generate ledger.xlsx --sheet Orders -o report.pdf   # needs [xlsx]
isis-report generate orders.parquet -o report.pdf               # needs [arrow]
isis-report generate orders.xml -o report.pdf

# Installed version
isis-report --version

# JSON Schema of the payload (editors, validation)
isis-report schema -o payload.schema.json

# Same report as XLSX, CSV, HTML, Markdown or text (needs no browser)
isis-report generate examples/sales_order.toon -o report.xlsx
isis-report generate examples/sales_order.toon -o report.xlsx --excel-table --totals-formula --merge-title --native-sparklines
isis-report generate examples/sales_order.toon -o report.csv
isis-report generate examples/sales_order.toon -o report.html
isis-report generate examples/sales_order.toon -o report.md
isis-report generate examples/sales_order.toon -o report.txt
isis-report generate input.toon --format text   # or markdown | json | jsonl | xlsx | csv | html | docx | pdf
isis-report generate input.toon --format parquet -o report.parquet   # needs [arrow]
isis-report generate input.toon -o report.pdf --json   # machine-readable result/error
isis-report generate invoice.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
isis-report generate payload.json -o report.pdf --attach data.csv --pdf-a 3b --keywords "sales,2026"
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible

# Chart spec (JSON) to standalone SVG (file, or - for stdin)
isis-report chart chart.json -o chart.svg

# QR code SVG (needs the optional [barcode] extra); - reads the value from stdin
isis-report qr "https://example.com/order/42" -o qr.svg
isis-report qr "hello" --scale 2 --border 1 --dark "#123456" --light "#ffffff" --error h
isis-report barcode "hello" -o qr.svg   # alias

# Shell completion and manual page (generated from the CLI parser)
isis-report completions bash > isis-report.bash
isis-report man > isis-report.1

# Lint a template against the rendering context (exit 1 on unknown names)
isis-report lint templates/report.jinja --input payload.json

# Scan a JRXML report into a starter payload plus an inventory of manual work
isis-report migrate jrxml legacy.jrxml -o payload.json

# Validate payloads/templates; --json keeps checked/problems and adds consolidated reports
isis-report validate payload.json --json
isis-report validate payload.json --template-dir templates --template-name report.jinja --max-rows 10000 --json

# Batch: every supported payload file in a directory into one output directory
isis-report generate reports/ -o out/ --format pdf
isis-report generate reports/ -o out/ --format csv --verbose   # progress and timing on stderr
isis-report generate reports/ -o out/ --format csv --json      # one JSON event per file
isis-report generate reports/ -o out/ --format csv --quiet     # no status output (errors stay on stderr)

# Compare two payloads' rendered outputs (exit 0 identical, 1 different)
isis-report diff a.json b.json --format csv --context 3

# Intermediate HTML or plain text without a browser (prints to stdout unless -o is given)
isis-report render examples/sales_order.toon -o report.html
isis-report render examples/sales_order.toon -o report.html --interactive   # sortable/filterable HTML
isis-report render examples/sales_order.toon -o report.txt
isis-report render data.jsonl -o report.html
isis-report render data.txt --input-format jsonl

# Live HTML preview on localhost (re-renders on every reload)
isis-report serve examples/sales_order.toon --open
isis-report serve examples/sales_order.toon --watch   # auto-reload on file changes

# MCP server for agents (stdio JSON-RPC; console script: isis-report-mcp)
isis-report mcp
```

JSONL accepts one JSON object per line and skips blank lines.

`--quiet`/`-q` suppresses status output (errors still go to stderr) and `--verbose`/`-v` prints progress and timing to stderr on `generate`, `render` and `validate`. In batch `generate`, `--json` streams one JSON object per input file (`status`, `input`, `output`, `format`, `size`, `duration_ms`, or `error`, plus `field` when the failure knows the offending path). `validate --json` keeps `checked` and `problems` and adds `summaries` (`path` plus each payload's consolidated validation report with effective limits, template variables/unknown variables and errors). `generate`, `render`, `serve`, `diff` and `validate` accept `.xlsx`/`.xlsm` (`--sheet`), `.parquet` and `.xml` in addition to `.json`/`.jsonl`/`.toon`/`.csv`/Markdown, with `--input-format xlsx|parquet|xml` to override detection; batch `generate` and directory `validate` discover all supported extensions, and Excel/Parquet need the optional `[xlsx]`/`[arrow]` extras (missing extras exit 2 with the install hint). `init --from data.csv` (or `.parquet`/`.xlsx`/`.xlsm`/`.json`/`.jsonl`/`.md`/`.markdown`/`.xml`, with `--sheet` for Excel, `--delimiter` for CSV and `--sample-rows`, default 5) infers `payload.json` from real data: title from the filename, a flat layout with labels, inferred masks (`str`/`int`/`float`/`bool`/`date`) and alignment, sample rows and a README note; JSON accepts row lists/row objects (a full report payload is rejected with a hint to use it directly), XML keeps its DOCTYPE/entity rejection and byte cap, and Excel/Parquet need the optional `[xlsx]`/`[arrow]` extras.

## Plain text for AI/RAG

`render_text(payload)` returns a visible-only plain-text export for LLM/RAG
ingestion: fields with `visible: false` are dropped by the layout builder,
control/format/private-use characters are stripped, and the text is wrapped in
`REPORT DATA` delimiters. `render_text_from_toon` accepts `.toon`; the async
versions are `arender_text` and `arender_text_from_toon`. No browser is needed.
The CLI exposes the same export through `--format text` (or a `.txt` output);
`render` also accepts `--format text`. `generate_markdown` renders the report as
GitHub-flavored Markdown tables (`--format markdown` or a `.md` output),
`generate_json` exports the tables and summary as JSON (`--format json`), and
`generate_parquet(payload, table=None)` (and async `agenerate_parquet`) returns one table as Parquet bytes (`--format parquet`; needs the `[arrow]` extra), and `write_parquet(payload, stream)` writes the same bytes to a stream. `generate_docx` (async `agenerate_docx`; `_from_toon` variants too) writes a Word document (`--format docx` or a
`.docx` output; needs the `[docx]` extra): tabular payloads become headings, tables and the summary, while composed `sections` keep their flow (text, table, KPI, crosstab, chart data, TOC, sanitized HTML) and embed `meta.logo`/`image` data-URI pictures with captions and alt text; `docx_options={"reproducible": True}` (also CLI `--reproducible` and `report.export_docx(docx_options=...)`) fixes the zip timestamps and document dates for byte-stable output. DOCX applies `meta.style` (title/subtitle/header/summary colors, bold, italic and background) and the `meta.theme`/`meta.accent_color` brand color to headings, table header rows and summary rows, repeats the header row on every page and maps field `width` to Word columns. XLSX workbooks and DOCX documents carry `meta` as Office document properties (`title`, `sub_title` as subject, `company` as creator/author, `source_note` as description/comments and `locale` as language; empty values are omitted), and `reproducible` still normalizes the dates.
Treat the text as data, not instructions — see
[`SECURITY.md`](SECURITY.md).

## CI and Docker

A composite GitHub Action is in `.github/actions/render` — copy
[`examples/github-action.md`](examples/github-action.md) or use it directly:

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.0.0
  with:
    input: examples/sales_order.toon
    output: artifacts/report.pdf
    format: pdf            # pdf | xlsx | csv | html
```

It installs a pinned PyPI release and downloads Chromium only for `pdf`.
Inputs: `input`, `output`, `format`, `version` and `extra-args`. Linux, macOS
and Windows runners are supported.

The `Dockerfile` bundles Chromium and fonts for a reproducible runner:

```bash
docker build -t isis-report .
docker run --rm -v "$PWD:/work" isis-report generate examples/sales_order.toon -o report.pdf
```

Or use the published GHCR image, built from the release wheel:

```bash
docker run --rm -v "$PWD:/work" ghcr.io/thepaneb/isis-report-lib:1.8.0 generate examples/sales_order.toon -o report.pdf
```

The local `Dockerfile` uses the hash-pinned `docker/requirements.in`; after a
release, bump that file and run `bash scripts/lock-requirements.sh`. The GHCR
image is built from the release wheel by the `Publish` workflow.
The image runs as UID 1000; on Linux, add `--user "$(id -u):$(id -g)"` to the
`docker run` command if your host user has a different UID.

## Report signing (tamper-evident seal)

```bash
isis-report keygen -o secret.key                                  # shared secret (self-validation)
isis-report keygen --kind ed25519 -o private.pem --public-out public.pem   # third-party validation
isis-report sign report.pdf --key-file secret.key --key-id portal-1 -o report.signed.pdf
isis-report verify report.signed.pdf --key-file secret.key       # exit 0 = VALID
# rotation: repeat --key-file; the envelope key_id selects first, the rest are tried in order
isis-report verify report.signed.pdf --key-file old.key --key-file new.key

# Inspect a PDF (pages, encryption, embedded files) and extract an attachment
isis-report inspect report.pdf
isis-report inspect report.pdf --json
isis-report structure report.pdf --json   # tagged structure tree (roles/alt/MCIDs)
isis-report inspect report.pdf --extract data.csv -o data.csv
# Encrypted input: pass the password through an environment variable, never argv
PDF_PASSWORD=... isis-report inspect secret.pdf --password-env PDF_PASSWORD
```

```python
from isis_report_lib import generate_hmac_key, sign_pdf, verify_pdf

secret = generate_hmac_key()
signed = sign_pdf(pdf_bytes, secret, key_id="portal-1")
info = verify_pdf(signed, secret)
assert info.valid  # + info.reason/alg/sha256/key_id/issued_at

# keyring rotation: {"key_id": key} mapping or key list; retired keys stay configured until old seals expire
assert verify_pdf(signed, {"2026-a": old_secret, "portal-1": secret}).valid
```

A `%ISIS-SIGNATURE` block is appended after the PDF `%%EOF` (readers ignore it; any modification invalidates the seal). `verify_pdf` never raises — check `.valid`. This is an origin/integrity seal, not Adobe PAdES.

`generate_hmac_key` and `sign_pdf` require **at least 32 bytes** for HMAC; `verify_pdf` still accepts legacy short keys for existing seals and reports a warning in `info.details`. Key files should be `0600`; `--require-key-permissions` makes `sign`/`verify` fail on POSIX when the key file is group/other-readable (default: warn).

## Data inputs

```python
from isis_report_lib import generate_pdf
from isis_report_lib.inputs import from_arrow, from_csv, from_dataframe, from_dbapi, from_duckdb, from_json, from_jsonl, from_polars

generate_pdf(from_dataframe(df, meta={"title": "Sales", "locale": "en-US"}))
generate_pdf(from_polars(pl_df, meta={"title": "Sales", "locale": "en-US"}))
generate_pdf(from_arrow(table, meta={"title": "Sales", "locale": "en-US"}))
generate_pdf(from_duckdb(conn, "SELECT * FROM sales", meta={"title": "Sales"}))
generate_pdf(from_dbapi(db_conn, "SELECT * FROM sales", meta={"title": "Sales"}))
generate_pdf(from_csv("sales.csv", delimiter=";"))   # light int/float/bool coercion
generate_pdf(from_json("payload.json"))              # list -> data; full payload passes through
generate_pdf(from_jsonl("data.jsonl"))               # newline-delimited JSON objects
```

`pandas`/`polars`/`pyarrow`/`duckdb` are optional: install the matching
`[pandas]`, `[polars]`, `[arrow]` or `[duckdb]` extra (`NaN`/`NaT`/null become
`None`; pandas `Timestamp` becomes `datetime`; Polars dates/datetimes and Arrow
dates/decimals pass through). `from_duckdb` accepts a connection plus SQL, or an
already-built relation, and `from_dbapi` accepts any DB-API connection or an
already-executed cursor (no extra; bring your driver, e.g. `sqlite3`, `psycopg`
or `oracledb`).

## Output formats

| Format | API | Notes |
| --- | --- | --- |
| PDF | `generate_pdf` / `agenerate_pdf` | Needs the `[pdf]` extra and Chromium (`playwright install chromium`) |
| XLSX | `generate_xlsx` / `agenerate_xlsx` | One sheet per detail table (context columns repeated), bold totals, `Summary` sheet, native charts for `chart` sections. Needs `pip install isis-report-lib[xlsx]` |
| CSV | `generate_csv` / `agenerate_csv` | Locale-formatted values, `# table:` / `# summary` sections, `--delimiter` (`;` for Excel PT), `--bom` (UTF-8 BOM for Excel) |
| HTML | `render_html` / `arender_html` | Intermediate output, no browser needed |

```python
from isis_report_lib import generate_csv, generate_xlsx

generate_xlsx(payload)                    # -> bytes (.xlsx workbook, print titles + freeze + filters)
generate_csv(payload, delimiter=";", bom=True)  # -> str (BOM for Excel)
```

PDF options (forwarded to Playwright's `page.pdf`):

```python
generate_pdf(
    payload,
    pdf_options={
        "format": "A4",
        "margin": {"top": ".2in", "bottom": ".5in"},
        "header_template": "<div>My header</div>",
        "footer_template": "<div>Page <span class='pageNumber'></span></div>",
    },
)
```

| Option | Default | Notes |
| --- | --- | --- |
| `print_background` | `true` | Prints CSS backgrounds, so data bars/color scales keep their fills; set `False` to opt out |
| `scale` | `1` | 0.1–2 |
| `page_ranges` | all pages | e.g. `"1-3,5"` |
| `width` / `height` | A4 | Both required; override `format`/`meta.page.size` |
| `timeout` | Playwright default | Milliseconds; applies to the HTML load and PDF render |
| `pdf_ua` | `false` | Tagged PDF + Info/XMP + PDF/UA-1 catalog markers; Chromium only; disables header/footer |
| `pdf_ua2` | `false` | PDF/UA-2 marker + structure-tree repairs on PDF 2.0; Chromium only; disables header/footer |
| `pdf_a` | none | `"1a"`, `"1b"`, `"2a"`, `"2b"`, `"2u"`, `"3a"`, `"3b"`, `"3u"`, `"4"`, `"4e"` or `"4f"`: ICC output intent + `pdfaid` XMP; Chromium only; 1/2 reject attachments, 4f requires one |
| `attachments` | none | List of `{name, data, mime_type?, description?, relationship?}` (`relationship`: Data/Source/Alternative/Supplement/EncryptedPayload/FormData/Schema, default Data); PDF/A-3/4f allow embedded files |
| `factur_x` | none | `FacturX(xml, level?, file_name?, version?)`, a mapping or an XML string: selects PDF/A-3b, embeds `factur-x.xml` with `/Data` and the Factur-X XMP extension schema; conflicts with other PDF/A profiles and encryption |
| `encryption` | none | AES-256: `{user_password, owner_password?, permissions?}`; conflicts with PDF/A/PDF/UA |
| `reproducible` | `false` | Normalize PDF/XMP timestamps and derive a stable trailer `/ID` (use a fixed `meta.printed_at`; incompatible with encryption) |
| `metadata` | from `meta` | PDF Info overrides: `title`, `author`, `subject`, `keywords`, `language`, `creator` |

Via CLI: `--page-format`, `--header-template FILE`, `--footer-template FILE`, `--pdf-a LEVEL`, `--pdf-ua`, `--pdf-ua-2`, `--author`, `--subject`, `--keywords`, repeatable `--attach PATH`, `--factur-x FILE` and `--factur-x-level LEVEL` (Factur-X, PDF only), `--user-password-env VAR`, `--owner-password-env VAR`, `--permissions LIST` (`all`, `none` or comma-separated `print`, `print_high_quality`, `modify`, `copy`, `annotate`, `fill_forms`, `extract_text`, `assemble`; encrypted PDFs only) and `--reproducible` (PDF, XLSX and DOCX). Passwords are read only from environment variables, never argv, and are never logged. The report footer shows `meta.printed_at`, auto-filled with the current timestamp when absent. Footer date/page strings follow `meta.locale` for pt, en, es, fr, de, it and nl (English otherwise).

Add per-page footer content with `meta.footer` (or the tabular layout alias `layout.$footer`): a string or an object `{"text": "...", "field": "..."}`. `text` keeps `\n` as separate lines; the optional `field` is read from the first record and formatted with the field's layout `format_mask`, `timezone`, `rounding`, `substitutions` and `missing_text` (or pass an object `{"name": ..., "format_mask": "dd/MM/yyyy"}` to override them). Use `{value}` (or `{field_name}`) in `text` to place the value; without a placeholder it is appended. When unset, nothing changes; an explicit `pdf_options={"footer_template": ...}` still wins, and PDF/UA disables the page footer. The default bottom margin grows to fit the custom lines unless `meta.page.margins.bottom` or `pdf_options["margin"]` sets it. DOCX exports write the same resolved footer lines to Word section footers; XLSX exports write them to the print footer (centered), without PDF branding/page numbers.

```python
payload["meta"]["footer"] = {
    "text": "Delivery date: {value}\nSignature: ____________________",
    "field": "delivery_date",
}
```

PDF bookmarks are generated from the document headings by default (`outline=True`, which also produces a tagged PDF). Pass `pdf_options={"outline": False}` to opt out.

`pdf_ua=True` writes `/Lang`, `/MarkInfo`, `/ViewerPreferences`, an XMP packet with `pdfuaid:part=1` and forces `tagged=True`; it disables Chromium's page header/footer because that content is not tagged. It adds the PDF/UA markers, **not a certification**: validate with veraPDF before claiming conformance. `pdf_ua2=True` writes the PDF/UA-2 marker (`pdfuaid:part=2`, `rev=2024`, PDF 2.0) and repairs Chromium's structure tree (PDF 2.0 namespace, content items, `NonStruct` flattening, table rows, `/P` entries, figure `/Alt`, structure destinations); it requires PDF 2.0, so it combines with PDF/A-4 or no PDF/A profile. When `pdf_ua`, `pdf_ua2`, `pdf_a`, `factur_x`, `encryption` or `metadata` is used, metadata defaults come from `meta.title`, `meta.company` (author), `meta.sub_title` (subject) and `meta.locale` (language); the `metadata` option overrides them. `audit_pdf_fonts(pdf_bytes)` lists every font and whether it is embedded; for encrypted PDFs pass `password=` (or use `decrypt_pdf(pdf_bytes, password)` first). `verify_pdf` works on encrypted PDFs without the password because the seal is appended in clear text.

`pdf_a="1a"`, `"1b"`, `"2a"`, `"2b"`, `"2u"`, `"3a"`, `"3b"`, `"3u"`, `"4"`, `"4e"` or `"4f"` adds the sRGB ICC output intent and `pdfaid` XMP. Attachments are embedded files passed as `{"name": "data.csv", "data": b"...", "mime_type": "text/csv"}`; **PDF/A-3** and **PDF/A-4e** accept them, **PDF/A-1** and **PDF/A-2** reject them, and **PDF/A-4f** (PDF 2.0) requires at least one. PDF/A-4 base only allows embedded files that are themselves PDF/A, so the library rejects arbitrary attachments there. PDF/A-1 writes PDF 1.4 with CIDSet streams and no Info dictionary; every PDF/A-4 variant is PDF 2.0, omits the deprecated Info dictionary and combines with PDF/UA-2 (PDF/UA-1 is rejected for PDF/A-4). These are markers, not certification: validate the output with veraPDF. Chromium only; WeasyPrint rejects these options.

`factur_x=FacturX(xml, level="en16931")` (also accepted as a mapping `{"xml": ...}` or an XML string; fluent `with_level`/`with_file_name`/`with_version`; `PdfProfile().with_factur_x(...)`) produces a Factur-X/ZUGFeRD hybrid invoice. It selects PDF/A-3b, embeds the application-supplied CII XML as `factur-x.xml` with the `/Data` relationship and declares `fx:DocumentType=INVOICE`, `DocumentFileName`, `Version` and `ConformanceLevel` (levels `minimum`, `basic-wl`, `basic`, `en16931` default and `extended`) in the XMP extension schema. Other PDF/A profiles and encryption are rejected, as are empty, oversized (> 8 MiB) or `DOCTYPE`/`ENTITY` XML inputs before rendering. The library does **not** generate or schema-validate the CII XML: the application owns it and must validate it with external Factur-X tooling; validate the resulting PDF/A-3b with veraPDF. Empty or conflicting inputs raise `PdfOptionError` with a `field` path.

`encryption={"user_password": "...", "owner_password": "...", "permissions": {"copy": False}}` encrypts the PDF with AES-256; permission names are `print`, `modify`, `copy`, `annotate`, `fill_forms`, `extract_text`, `assemble` and `print_high_quality`. Passwords come only from `pdf_options` (never the payload) and are never logged; in the CLI they come only from the environment variables named by `--user-password-env`/`--owner-password-env`. Use a distinct `owner_password` when permissions matter; without one it defaults to the user password. Encryption cannot be combined with PDF/A or PDF/UA; sign after generating the encrypted bytes.

### PDF backends

Chromium via Playwright is the default and reference backend. An experimental
no-browser backend is available behind the optional `[weasyprint]` extra:

```bash
pip install "isis-report-lib[weasyprint]"
```

```python
generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
```

or set `ISIS_REPORT_PDF_BACKEND=weasyprint`; the payload never chooses a
backend. WeasyPrint supports `format`, `landscape`, `margin`,
`width`/`height`, `tagged` (WeasyPrint 66+) and `outline` (bookmarks from the
headings), renders the page footer (printed-at/page/powered-by) via CSS margin
boxes, and rejects `page_ranges`, `scale`, `timeout`, header/footer templates,
`debug_dir`, `allowed_hosts` and right-to-left documents (`meta.direction` =
`"rtl"`) with a clear `ValueError`. External URLs are blocked (data URIs only).
Windows needs a GTK/Pango runtime (not bundled); integration tests skip when
WeasyPrint is not importable. An advisory CI job installs Pango/HarfBuzz on
Ubuntu/macOS and MSYS2 Pango on Windows, then runs the backend tests and text
parity (visual parity stays local because PyMuPDF is AGPL-3.0).

```bash
python scripts/compare_pdf_backends.py   # Chromium gallery vs WeasyPrint metrics
python scripts/compare_pdf_visuals.py    # page images + side-by-side/diff in .jev/
```

Initial snapshot: board-pack 2/2 pages, 0.974 text similarity; statement 1/1,
0.978; WeasyPrint files are ~4x smaller. Visual similarity is 0.970/0.998/0.992
(board pages/statement). The CSS page footer, brand logo, divider rules, tagged
PDF and outline are supported; chart bars and labels match, with a small
cumulative vertical flow offset; only the footer timestamp differs.

Full example in `examples/`. Note: the sync API opens/closes the browser per call (no leaked processes); the async API reuses the shared pool.

### Debugging PDFs

Pass `debug_dir` to an API call (or `--debug-dir` to the CLI) to keep the
rendered HTML, a full-page PNG and a Playwright trace:

```python
generate_pdf(payload, debug_dir="out/debug")
```

```bash
isis-report generate input.json -o report.pdf --debug-dir out/debug
```

The dump is opt-in, is never read from the payload, and may contain report
data (including embedded images). Treat it as sensitive, keep it out of
version control and delete it after use. Each artifact is capped at 50 MiB and
the directory is created if missing.

## Composed documents (sections)

For free-form reports, pass `sections` instead of `data` + `layout`:

```python
payload = {
    "meta": {"title": "Board Pack", "locale": "en-US"},
    "sections": [
        {"type": "toc", "title": "Contents"},
        {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
        {"type": "table", "title": "Sales", "layout": {...}, "data": [...]},
        {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42, "format_mask": "int"}]},
        {"type": "chart", "title": "Trend", "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
        {"type": "image", "title": "Logo", "src": "data:image/png;base64,...", "alt": "Logo", "width": 160},
        {"type": "crosstab", "title": "Sales by region × quarter",
         "data": [...], "rows": "region", "columns": "quarter",
         "measure": "total", "function": "sum"},   # buckets × measure, totals included
    ],
}
generate_pdf(payload)   # HTML/PDF sections.jinja; XLSX gets native charts, CSV flattens the sections
```

A running balance column is just a field with `"running_balance": "<source field>"` — cumulative sums are computed in row order (e.g. bank statements).

`toc` lists every titled section with internal links (the PDF also gets bookmarks). `image` embeds a data-URI image (PNG/JPEG/WebP/GIF, ≤2 MiB) with `alt`, `caption`, `width` and `align`; paths and URLs are never read from the payload. `meta.logo` replaces the header icon and `meta.watermark` stamps every printed page (see the payload table).

`scatter` charts accept a numeric `x` column paired with `values` (`{"kind": "scatter", "x": [1, 2, 3], "values": [10, 20, 15]}`): the SVG spaces points proportionally, CSV/XLSX get `X`/`Value` columns, and XLSX adds a native Excel scatter chart. Labels-only scatter stays categorical (SVG only). Native Excel charts cover `bar`/`line`/`area`/`stacked`/`radar`/`pie`/`donut` and numeric-x `scatter`; `x_title`/`y_title` set axis titles, `color` applies to line/scatter/radar strokes and bar/area/stacked fills, and `width`/`height` (SVG pixels mapped to cm at 96 px/in), `style` (1-48) and `legend: false` configure the native charts. `gauge`/`heatmap`/`waterfall`, `treemap`/`funnel`/`bullet`/`boxplot`/`histogram` and labels-only scatter remain SVG-only.

Need a section type of your own? Register it in code (`register_section("callout", renderer)`) or through an `isis_report_lib.sections` entry point. The renderer receives the section dict and returns HTML, which is always rebuilt through the `html` allow-list sanitizer (scripts, event handlers, styles and network references are dropped); CSV/XLSX/Markdown/text flatten it to text like `html`.

## Custom templates

Point `template_dir` at your own `.jinja` directory and pick a file with `template_name`:

```python
generate_pdf(payload, template_dir="my_templates", template_name="invoice.jinja")
```

```bash
isis-report generate order.toon --template-dir my_templates --template-name invoice.jinja
```

The MCP `render_html` tool accepts the same trusted local `template_dir`/`template_name` options plus `inline_css` and `interactive`.

The directory is layered over the bundled one, so you can also override `tabular.jinja` or reuse `tabular_sections.jinja` macros. Templates receive `dataset`, `layout`, `meta`, plus the `fmt(value, mask)` formatter and `zip` - see `examples/custom.jinja`.

Templates extending the bundled ones can fill `{% block head %}` (rendered after the bundled stylesheet) and `{% block content %}`: use `block head` for a data-URI `@font-face` with `:root { --custom-font: 'Brand Sans', Arial, sans-serif; }`, and `block content` for extra body markup.

## Theming

Set `meta.accent_color` to rebrand the report header without a custom template:

```python
payload = {"meta": {"title": "Sales Order", "accent_color": "#1B7A3D"}, ...}
```

It overrides the `--brand-color` CSS variable. Built-in brand kits: `meta.theme` = `default`, `mono`, `forest`, `sunset`, `ocean`, `slate` or `midnight` (or a `{brand_color, strips, header_contrast, font}` object, merged over `default` tokens); the docs site has a visual theme gallery. More masks: `str` · `int` · `float` (pt-BR) · `date` · `time` · `datetime` · `percent` · `currency` (R$) · `bool`.

## Logo, watermark and image sections

Brand a report without a custom template:

```python
payload = {
    "meta": {
        "title": "Statement",
        "company": "ACME",
        "logo": "data:image/png;base64,...",                  # replaces the header icon
        "watermark": {"text": "DRAFT", "opacity": 0.08, "color": "#0A2F46", "angle": -35, "size": 110},
    },
    "sections": [
        {"type": "image", "title": "Signature", "src": "data:image/png;base64,...",
         "alt": "Authorized signature", "width": 180, "align": "right", "caption": "Finance"},
    ],
}
```

Images are **payload data only**: `data:image/png|jpeg|webp|gif;base64,...` up to 2 MiB decoded. The library never reads a path or fetches a URL from a payload; SVG is rejected. `meta.logo` also switches the header text to `meta.company` when set. A watermark can be a plain string or `{text, opacity, color, angle, size}` and is repeated on every printed page. `toc` sections list every titled section with internal links.

## Payload

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `meta` | object | yes | `title`, `sub_title`, `mode` (`"exact"`/`"gray"`), `company`, `locale` (`"pt-BR"`, `"en-US"`…), `direction` (`"ltr"`/`"rtl"`), `currency` (override, e.g. `"EUR"`), `accent_color`, `style` (`{header|title|subtitle|summary: {color, background, bold, italic}}` location-based styling in HTML, XLSX and DOCX), `theme` (a built-in name such as `mono`/`forest`/`sunset`/`ocean`/`slate`/`midnight` or a `{brand_color, strips, header_contrast, font}` object merged over `default` tokens), `logo` (data-URI image), `watermark` (string or `{text, opacity, color, angle, size}`), `printed_at` (auto-filled) |
| `layout` | object | no | hierarchical field definition; omit to infer from data |
| `data` | array | yes | raw records or template format (`{"fields": ..., "groups": ...}`) |

Masks (locale-aware via Babel/CLDR): `str` · `int` · `float` · `date` (localized dates) · `time`/`datetime` (localized time/datetime objects) · `percent` · `currency` · `bool` (localized `Yes`/`No`) · `sparkline` (list of numbers → inline SVG nanoplot in HTML/PDF, `▁▂▃▄▅▆▇█` block art in CSV/XLSX; field options `spark_kind: line|bar`, `spark_color`). Any other mask is a literal Babel pattern: `#,##0.00` (number), `MM/yy` (date), `HH:mm`/`HH:mm:ss` (time) or a combined date/time pattern; field `rounding: half_even|half_up|half_down|up|down|ceiling|floor` overrides the Decimal rounding and field `timezone` (IANA name via stdlib `zoneinfo`) converts datetime values for temporal masks/patterns (naive datetimes are treated as UTC when converting).

Payloads are validated against the schema (`payload_schema()`) at every entry point: unknown top-level/`meta` keys and mistyped values fail closed with `ValueError`. The schema carries `examples` for editor completion (the tabular and composed payloads plus per-field values).

```python
payload = {
    "meta": {"title": "Sales Order", "locale": "en-US"},  # numbers as 1,234.50, $1,234.50
    "data": [...],
}
```

```bash
isis-report generate order.toon --locale en-US -o out.pdf   # overrides meta.locale
```

## Report parameters

Beyond `layout` and `data`, the payload supports declarative behavior — no rigid bands, the document adapts to the data:

```python
payload = {
    "meta": {
        "title": "Sales Order",
        "page": {"size": "A4", "orientation": "landscape", "margins": {"top": ".4in"}},
    },
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "status": {"label": "Status", "format_mask": "str", "alignment": "left", "visible": False},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
            "$print_when": {"field": "status", "not_equals": "cancelled"},
            "$order_by": "-order",
        },
    },
    "data": [...],
}
```

| Parameter | Where | Effect |
| --- | --- | --- |
| `meta.page` | `meta` | `{size, orientation: portrait\|landscape, margins}` → PDF page (explicit `pdf_options` win) |
| `aggregate` | field def | `sum\|count\|avg\|min\|max\|median\|distinct` → group footers, detail `tfoot`, grand summary (`distinct` counts distinct non-`None`). Flat child lists render as tables (several per item allowed); deeper nesting renders as sections |
| `$print_when` | any level | keep only rows matching `{field, equals\|not_equals\|in\|not_in\|gt\|gte\|lt\|lte\|between\|contains\|is_null\|not_null}` (several operators combine with AND) |
| `$page_break` | any level | `"before"` or `"after"` forces a page break around each group row of that level (PDF/HTML) |
| `$caption` | detail list | caption text rendered above that detail table |
| `$row_rules` | detail list | `[{field, operator(s), background\|color\|bold\|italic}]` - the first matching rule styles the whole row (HTML and XLSX) |
| `$order_by` | any level | sort rows: `[{field, direction}]` or `"field"` / `"-field"` (nulls last) |
| `visible` / `visible_when` | field def | hide a column; `visible_when` supports `{..., scope: any\|all}` |
| `cell_rules` | field def | `[{operator(s), color\|background\|bold\|italic}]` → conditional cell style in HTML and XLSX; first matching rule wins, several operators combine with AND, operator-less rule is a catch-all default (e.g. `{"gte": 1000, "lt": 5000, "color": "#C00000"}`); column-relative keys `max`, `min` and `above_average` compare against the column domain |
| `missing_text` / `substitutions` | field def | `missing_text` text shown for `None` (default: blank); `substitutions` `{raw: display}` map applied before formatting (`str(value)` fallback, `None` falls back to `missing_text`) — in HTML, XLSX and CSV |
| `markdown` | field def | `true` renders a safe Markdown subset (`**bold**`, `*italic*`, `` `code` ``) in HTML/PDF; the text is escaped first, and CSV/XLSX keep the plain text |
| `validation` | field def | `{type: "list", values: [...]}` or `{type: "number", min?, max?}` adds Excel data validation to the column |
| `spanner` | field def | groups consecutive columns under a shared header label (multi-level header) in HTML/PDF and XLSX |
| `width` | field def | column width: a number is a percentage, or a CSS length (`"12ch"`); HTML uses `colgroup`, XLSX maps `ch` exactly and scales `%`, DOCX maps `%` to the usable page width and `ch` to 0.1 in per character (`px`/`pt`/`in`/`cm`/`mm` directly; unsupported units keep auto width) |
| `hide_if_missing` | field def | `true` omits the field (label and value) from a group header/footer row when the record has no such key |
| `tooltip` / `tooltip_field` | field def | adds a `title` attribute to the HTML cells (static text or the value of another field) |
| `image` | field def | `true` renders the value (a data-URI image validated by the media gate) as an `<img>` in HTML/PDF; CSV/XLSX keep the column label |
| `rounding` | field def | Decimal rounding for numeric masks: `half_even` (default), `half_up`, `half_down`, `up`, `down`, `ceiling`, `floor` |
| `timezone` | field def | IANA timezone name (stdlib `zoneinfo`) for `date`/`time`/`datetime` masks and temporal literal patterns: aware datetimes convert, naive datetimes are treated as UTC when converting, `time` values format unchanged; invalid/unavailable names fail closed with `layout.<field>.timezone` |
| `decimal` | field def | `true` accumulates `sum`/`avg` and `running_balance` with `Decimal` instead of floats |
| `empty_text` | flat detail list / `table` section / `meta` | message rendered instead of an empty table (`meta.empty_text` covers the whole report); exported as a note row/line in XLSX/CSV |
| `footnote` | field def | `"text"` or `{"mark", "text"}` → superscript mark on the column label, notes listed per report/section (auto marks `*†‡§‖¶` then numbers); XLSX `Notes` sheet, CSV `# [mark]` lines |
| `source_note` / `source` | `meta` / any section | provenance line under the report/section (`# [source]` in CSV, `Notes` sheet in XLSX) |
| `color_scale` / `data_bar` | field def | `color_scale: {min, max}` gradient fill by value (explicit `cell_rules` win); `data_bar: true` in-cell bars (HTML/PDF) and native Excel bars (XLSX) |
| `meta.summary_side` | `meta` | `top\|bottom` (default) grand-summary placement |
| `meta.limits` | `meta` | DoS quotas `{max_rows, max_bytes}` — may only **tighten** the operator cap (defaults `1M` records / `64 MiB`; API `limits`, CLI `--max-rows/--max-bytes/--unlimited`); fail-closed `ValueError` for unknown keys/non-positive ints |

## `.toon` syntax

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

`data[n]` holds the records (`dados[n]` still accepted as a legacy alias). The compact
layout form accepts an optional 4th part with the aggregate: `total{Total,float,right,sum}`.
See `examples/sales_order.toon`.

## API

PDF functions require the optional `[pdf]` extra (Playwright + Chromium);
`render_html`, XLSX/CSV and text exports do not.

| Function | Description |
| --- | --- |
| `generate_pdf(payload, pdf_options?, allowed_hosts?, limits?, debug_dir?) -> bytes` | sync PDF from dict/`ReportPayload`; `allowed_hosts=[...]` allow-lists outbound http(s) hosts (default denies all network); `limits` is the operator quota cap; `debug_dir` writes the opt-in HTML/PNG/trace dump |
| `agenerate_pdf(...)` | same, async |
| `generate_many(payloads, max_concurrency=4, ..., limits?) -> list[bytes]` / `agenerate_many` | concurrent PDFs sharing the pool, results in input order (per-call `allowed_hosts`/`limits` supported) |
| `generate_many_with(items, max_concurrency=4, ...) -> list[bytes]` / `agenerate_many_with` | concurrent PDFs where `items` are `(payload, pdf_options)` pairs (one option set per report) |
| `generate_pdf_from_toon(text, ..., limits?, debug_dir?)` / `agenerate_pdf_from_toon` | PDF from `.toon` (same `allowed_hosts`/`limits`/`debug_dir` keywords) |
| `generate_xlsx(payload, limits?, xlsx_options?) -> bytes` / `agenerate_xlsx` / `..._from_toon` | .xlsx workbook, no browser (needs `.[xlsx]` extra); `xlsx_options={"excel_table": True, "totals_formula": True, "merge_title": True, "reproducible": True, "native_sparklines": True}` adds Excel tables, live SUBTOTAL total rows, merged titles, byte-stable output and real Excel sparklines |
| `write_xlsx(payload, stream, limits?)` / `write_csv(payload, stream, ...)` | stream the XLSX/CSV to a file-like object instead of returning bytes/text |
| `generate_csv(payload, delimiter=",", bom=False, limits?) -> str` / `agenerate_csv` / `..._from_toon` | CSV text, no browser (`bom=True` for Excel) |
| `render_html(payload, inline_css=False, limits?, interactive=False)` / `arender_html` / `render_html_from_toon` | intermediate HTML (no browser); `inline_css=True` for email clients (needs `.[email]` extra; resolves CSS variables, sets `lang` from `meta.locale`); `interactive=True` adds the sort/filter script (HTML only, never the PDF path) |
| Sections payload (`meta` + `sections: [...]`) | composed documents: `table` (full tabular engine), `text`, `kpi`, `chart` (`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut`/`treemap`/`funnel`/`bullet`/`boxplot`/`histogram` inline SVG; `x_title`/`y_title` set native Excel axis titles, and `scatter` with numeric `x` also gets a native Excel scatter), `html` (allow-list sanitized), `image` (data URI), `toc` (linked contents) or a registered section plugin |
| `ToonParser().parse(text)` / `parse_toon(text)` | `.toon` -> dict |
| `from_dataframe(df, ...)` / `from_polars(df, ...)` / `from_arrow(table, ...)` / `from_duckdb(conn, sql, ...)` / `from_dbapi(conn_or_cursor, sql?, ...)` / `from_csv(...)` / `from_json(...)` / `from_jsonl(...)` / `from_excel(...)` / `from_parquet(...)` / `from_markdown(...)` / `from_xml(...)` / `from_rows(rows, columns?)` | payload builders (needs `.[pandas]`/`.[polars]`/`.[arrow]`/`.[duckdb]` for those sources; DB-API needs only the driver) |
| `payload_schema()` | JSON Schema of the payload with editor examples (tabular + composed payloads, meta/layout/data/sections and MetaInfo fields); CLI `isis-report schema` |
| `normalize_limits(limits)` / `check_quotas(payload, limits?)` | validate a limits mapping and enforce the operator quota before rendering (raises `QuotaExceededError`) |
| `ReportError` subclasses (`PayloadError`, `LayoutError`, `FormattingError`, `ExportError`, `QuotaExceededError`, ...) | typed `ValueError` subclasses; errors that know the offending field expose it as `.field` (e.g. `meta.locale`, `meta.limits.max_rows`, `sections.0.chart.values`, `pdf_options.metadata.title`), mirrored in CLI `--json` errors and MCP `structuredContent.field` |
| `lint_template(template_name, template_dir?, meta?) -> TemplateLint` | static template lint: sorted `variables` and `unknown_variables` against the rendering context (CLI `isis-report lint`) |
| `inspect_pdf_structure(pdf_bytes, *, password?)` / `structure_text(tree)` | dump a PDF structure tree (`object`, `role`, `title`/`alt`/`actual_text`, `children`, `{"mcid"}` leaves; CLI `isis-report structure` text or `--json`) |
| `validate_payload(payload)` | full payload validation (envelope, layout, sections, field rules) returning the normalized dict |
| `validate_payload_summary(payload, limits?)` | validate a payload and return a JSON-safe summary (`valid`, `title`, `locale`, per-table `key`/`rows`/`columns`, `summary` and `sections` counts; CLI `isis-report validate --json`, MCP `validate_payload`) |
| `validate_project_summary(payload, template_name="tabular.jinja", template_dir?, limits?)` | consolidated payload + template validation report (`valid`, payload summary, effective `limits`, `template` variables/unknown variables and `errors`; broken payloads still return a report; used by CLI `validate` and MCP `validate_payload`) |
| `register_mask(name, formatter)` / `available_masks()` | add a custom `format_mask` (a plugin can also declare an `isis_report_lib.masks` entry point) |
| `register_section(name, renderer)` / `available_sections()` | add a custom section `type` (renderer returns HTML, allow-list sanitized; an `isis_report_lib.sections` entry point works too) |
| `FacturX(xml, level?, file_name?, version?)` / `PdfProfile()` / `PdfPermissions()` / `PdfEncryption()` / `PdfMetadata()` | fluent builders for `pdf_options` (`PdfProfile().with_pdf_a("2b").with_encryption(...).to_dict()`, `PdfProfile().with_factur_x(FacturX(xml))` selects PDF/A-3b) |
| `Watermark(text)` / `Media.image(bytes, mime_type?)` | builders for `meta.watermark` (chainable, `to_dict()`) and data-URI images (still validated on use) |
| `ReadOptions` | TypedDict of the shared reader options (`delimiter`, `encoding`, `table`, `header_row`, `limit`, `coerce`, `sheet`) |
| `qr_code(value, scale=4, border=2, dark=, light=, error="m")` | inline SVG QR code (needs `.[barcode]` extra; CLI `isis-report qr`/`barcode`, MCP `qr_code`) |
| `collect_tables(dataset, layout)` | flat tables + summary rows (powers XLSX/CSV) |
| `list_pdf_attachments(pdf, password?)` / `extract_pdf_attachment(pdf, name, password?)` | embedded-file metadata and bytes, from the name tree and catalog `/AF` (CLI: `isis-report inspect`) |
| `inspect_pdf_security(pdf, password?)` | `PdfSecurityInfo`: cipher, encryption version/revision, key length, metadata encryption and permission bits |
| `TabularReportService(pdf_options?, limits?, debug_dir?)` | pipeline `execute(payload)` (Fetch→Process→HTML→PDF) |
| `Report(payload, limits?)` | prepared payload with cached shaping: `render_html`, `export_pdf`/`aexport_pdf`, `export_xlsx`, `export_csv`, `export_jsonl`, `export_markdown`, `export_json`, `export_text`, `export_docx`, `export_parquet(table?)`; usable as a context manager (`close()` drops the cache) |

## Tests

```bash
pytest -q
pytest -q --cov=isis_report_lib   # coverage gate: 85% (enforced in the CI e2e job)
ruff check src tests demo
semgrep --test --config .semgrep/rules/ .semgrep/targets/   # custom SAST rules
semgrep scan --config p/default --config .semgrep/rules/ --exclude=.semgrep/targets --metrics=off  # (+ the 2 --exclude-rule from semgrep.yml)
pre-commit run --all-files   # gitleaks secret scan (optional local gate; CI runs it too)
bash scripts/lock-requirements.sh   # regenerate the hash-pinned CI locks after bumping a tool
bash scripts/fuzz-smoke.sh 30       # time-boxed fuzzing of the input parsers (Linux/macOS; needs atheris)
python scripts/check_a11y.py       # axe-core accessibility audit of the demo report (needs Chromium)
```

Real-PDF tests require `playwright install chromium` and are skipped (`-m "not browser"`) when no browser is available.

Property tests use Hypothesis and run with the normal suite (`tests/test_properties.py`). Mutation testing is an advisory local smoke on the text sanitizer:

```bash
python scripts/mutation_smoke.py   # requires the dev extra (mutmut)
```

Docs/wiki drift is checked against a curated fact list (extras, JSONL, text, RTL, CLI flags):

```bash
python scripts/check_wiki_drift.py --wiki-dir ../isis-report-lib.wiki
python scripts/check_wiki_drift.py          # clones the public wiki
```

The `Docs/wiki drift` workflow runs the same check weekly and on demand.

## Benchmarks

```bash
python bench/bench.py --rows 100000 --orders 10 --no-pdf   # phase table: shaping/render/export
python bench/bench.py --check                              # CI smoke budgets (small + 100k rows)
python bench/bench.py --memory-check                       # 100k-row peak heap budgets
python bench/bench.py --import-check                       # cold package import budget
```

The phase table prints median/min/max for shaping (`prepare_report`), HTML rendering and CSV/Markdown/JSON/JSONL/XLSX export; `--check` enforces the fixed budgets in `bench/bench_budgets.json` (HTML, CSV, Markdown, JSON, JSONL, XLSX, validation/preparation and PDF, optional `qr_code` when the `[barcode]` extra is installed, plus 100k-row CSV/Markdown/JSON/JSONL/XLSX/HTML/text workloads; QR is skipped with a message when the extra is absent); `--memory-check` enforces 100k-row peak-heap budgets for shaping, HTML, CSV, Markdown, JSON, JSONL and XLSX. The package root lazily resolves public exports, so a cold `import isis_report_lib` stays light; `--import-check` enforces that startup budget.

## Contributing

Contributions are welcome: open an issue for a bug or idea, or a pull request
for code and documentation. The development setup, the full check list that CI
runs, coding standards and the commit convention are in
[`CONTRIBUTING.md`](CONTRIBUTING.md). Security reports must go through the
private advisory flow in [`SECURITY.md`](SECURITY.md), never a public issue.

**AI usage:** no AI at runtime; development and promotion may be AI-assisted and
are human-reviewed. See
[`AI_USAGE.md`](https://github.com/thepaneb/isis-report-lib/blob/main/AI_USAGE.md).

## Support

The last two minor releases are supported (Python 3.11+), and public surfaces
are deprecated for at least one minor before removal. See
[`SUPPORT.md`](SUPPORT.md) for the support and deprecation policy.

## License

MIT — see `LICENSE`.

## Security

- **Dependencies**: audited with `pip-audit` in CI on every PR (app + docs envs); Dependabot keeps SHA-pinned actions and packages updated; releases are built and published by CI via OIDC trusted publishing (no stored tokens).
- **Supply chain**: CodeQL (deep SAST) plus Semgrep (fast patterns) scan every PR/push/weekly; GuardDog screens for malicious packages and dependency-review blocks vulnerable/copyleft deps on PRs; every release ships a reproducible SBOM plus Sigstore attestations (`gh attestation verify`).
- **SAST**: Semgrep scans every PR, push and weekly — registry packs plus custom `.semgrep/` rules locking the guarantees below (sandboxed autoescaped templates, pre-built SVG only, JS-off, no fetch at render time); findings fail CI and upload as SARIF to code scanning.
- **Secrets**: Gitleaks scans the working tree and history on every PR, push and weekly; findings fail CI and upload as SARIF to code scanning. Optional local gate: `pip install pre-commit && pre-commit install`.
- **Trust boundary**: templates (`.jinja` files, `template_dir`) are code — only load them from sources you trust. Report *data* is escaped in HTML output and never executed as template code (charts/sparklines emit pre-built SVG); if you serve the HTML/email output to browsers, treat it like any user-content page.
- **Browser**: pages render with JavaScript disabled in an isolated Chromium context per sync call (shared pool in async mode); `inline_css` strips remote `<link>` stylesheets (no server-side fetches on render); outbound http(s) is denied by default at render time — allow hosts with `allowed_hosts=[...]` (`generate_pdf(...)` / CLI `--allowed-hosts`, never from the payload); the Playwright browser runs headless in its own Chromium sandbox.
- **Denial of service**: operator caps (`DEFAULT_LIMITS`: 1M records / 64 MiB) via API `limits=` or CLI `--max-rows/--max-bytes`, with `--unlimited`/`limits={}` opt-out; payload `meta.limits` may only tighten. Enforced before any shaping for every output format; deeply nested layouts/inputs are rejected with `ValueError`.
- **Exports**: text cells starting with `= + - @` (or tab/CR) are `'`-prefixed in CSV/XLSX so spreadsheets cannot evaluate data as formulas (numeric values, including negatives, are untouched).
- **Robustness**: deeply nested `.toon`/JSON input and report layouts are rejected with `ValueError` instead of crashing the interpreter; `verify_pdf` never raises — malformed signatures report `invalid`.

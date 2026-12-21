# How it compares

There is no single best PDF library - the right choice depends on where the
layout lives, which outputs you need and how much runtime you can ship. This
page is a fair summary of the main alternatives, last reviewed in December
2026. WeasyPrint, ReportLab and fpdf2 are mature and actively maintained; this
project is newer, so weigh maturity and ecosystem accordingly. Pick by
constraint, not by feature count. The default PDF backend is Chromium; an
experimental WeasyPrint backend is available behind the `[weasyprint]` extra.

| | **isis-report-lib** | [WeasyPrint](https://weasyprint.org/) | [ReportLab](https://www.reportlab.com/) | [fpdf2](https://py-pdf.github.io/fpdf2/) |
|---|---|---|---|---|
| **Layout model** | Jinja/HTML + hierarchical data | HTML/CSS | Python API (canvas/platypus) | Python API |
| **PDF engine** | Chromium via Playwright | own renderer | own renderer | own renderer |
| **Browser required** | Yes, for PDF (via the `[pdf]` extra) | No | No | No |
| **CSS support** | Full Chromium | CSS Paged Media | Own styles | Limited |
| **JavaScript** | Disabled at render | Not executed | N/A | N/A |
| **Outputs** | PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, Parquet, DOCX, plain text | PDF, PNG | PDF (+ bitmap via `renderPM`) | PDF |
| **Inputs** | dicts, JSON/JSONL, CSV, TOON, XML, Markdown, Parquet, Excel, dataframes/Polars/Arrow/DuckDB/DB-API | HTML/CSS strings | Python API | Python API |
| **Nested records** | Built in (groups → sections/tables) | Manual | Manual | Manual |
| **Tables + totals** | Built in (`aggregate`, crosstab) | Manual HTML | Platypus tables | Manual |
| **Charts** | 16 inline SVG kinds (PDF/HTML); native Excel charts for bar/line/area/radar/stacked/pie/donut/numeric scatter (XLSX) | External/HTML | External | External |
| **PDF/A + PDF/UA** | Markers for 11 PDF/A profiles (1a-4f) and PDF/UA-1/2; validate with veraPDF (not certification) | No built-in PDF/A | No built-in PDF/A | No built-in PDF/A |
| **PDF encryption** | AES-256 with permissions, opt-in | No | Standard password encryption | Owner-password encryption |
| **Signing** | HMAC-SHA256 / Ed25519 origin/integrity seal (not PAdES) | - | - | - |
| **Runtime footprint** | Base install is browser-free; `[pdf]` adds Playwright + Chromium; `[core]` adds the optional native XLSX writer | Pango/fontconfig | Pure Python | Pure Python |
| **Automation and agents** | CLI (single/batch/validate/diff/migrate), MCP server (tools/resources/prompts), GitHub Action, Docker, Python API | Python API / CLI | Python API | Python API |

## When to choose each

**isis-report-lib** - data-heavy reports made of nested records, where the same
payload must also produce PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, Parquet,
DOCX or plain text, and where you want quotas, a tamper-evident seal, native
Excel charts or Jinja templates without writing a server. The PDF cost is
Chromium via the optional `[pdf]` extra; HTML, XLSX, CSV and text run without a
browser. PDF post-processing adds PDF/A, PDF/UA and AES-256 encryption markers,
and the optional `[core]` extra accelerates the XLSX writer. The sync API starts
a browser per PDF call; the async API reuses a pool. The CLI, MCP server,
GitHub Action and Docker image cover automation. If you only need simple PDFs
or cannot ship a browser, one of the alternatives is a better fit.

**WeasyPrint** - HTML/CSS designs that must become PDFs without a browser.
Excellent CSS Paged Media support (running headers, page counters, named
pages) and a much smaller runtime than Chromium. You still write the HTML
yourself; nested data shaping, spreadsheets and signing are application code.

**ReportLab** - precise programmatic control over every element, a long track
record in invoice/statement pipelines, and no browser or system libraries. The
trade-off is that layout is code: tables, page breaks and styles are assembled
explicitly, and HTML/CSS is not the primary model.

**fpdf2** - a small, pure-Python dependency for straightforward PDFs. Great for
scripts, labels and simple reports; basic HTML support but far less CSS than
Chromium or WeasyPrint. You build the document cell by cell.

## Migrating

Moving an existing report? Start at the [migration hub](migration.md): it
links the [JasperReports guide](jasper-migration.md) (with the JRXML starter
scanner), the [Python report-library guide](python-migration.md) for ReportLab,
WeasyPrint and fpdf2 (with the PDF comparison helper), the
[Styler/Great Tables recipes](how-to/cookbook.md) and the Rust port's
[migration guide](https://github.com/thepaneb/rust-isis-report-lib/blob/main/docs/migration-python.md).

## Notes on the comparison

- "Signing" means an application-level origin/integrity seal. `isis-report-lib`
  is **not** a PAdES implementation; none of these libraries replaces a
  qualified electronic signature.
- PDF/A and PDF/UA output from `isis-report-lib` are conformance **markers**,
  not a certification: validate with veraPDF before claiming conformance.
- isis-report-lib denies outbound http(s) at render time by default and runs
  Chromium with JavaScript disabled; if you allow hosts, treat the rendered
  HTML as untrusted content.
- Footprint is qualitative: ReportLab and fpdf2 are pure Python, WeasyPrint
  needs Pango/fontconfig, and isis-report-lib needs Playwright plus Chromium
  only for PDF (the `[pdf]` extra).
- The `.toon` input format is specific to this project; JSON and Python dicts
  are the portable path.

See the [gallery](gallery.md) for real outputs and the
[user guide](guide.md) for the full feature set.

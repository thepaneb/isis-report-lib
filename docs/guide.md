# How-to guides

Task-oriented guides for everyday work with isis-report-lib. Each guide stands
alone and covers one job; the
[README](https://github.com/thepaneb/isis-report-lib#readme) stays the
exhaustive reference (every parameter table lives there). New to the library?
Start with the [first report tutorial](tutorials/first-report.md).

## Data and layout

- [Loading data](how-to/loading-data.md) - JSON, JSONL, CSV, `.toon`, XML,
  Markdown, Parquet, dataframes, DuckDB and DB-API.
- [Shaping the report](how-to/shaping-report.md) - nested groups, aggregates,
  sorting, visibility, styling, themes, masks and column options.

## Recipes

- [Cookbook](how-to/cookbook.md) - copy-paste payloads for common shapes:
  decimals, running balances, filters, highlights, themes, crosstabs, Excel
  extras, PDF/A archives and batch commands.

## Output and PDF

- [Debugging a PDF](how-to/debugging-pdf.md) - HTML/PNG/trace dumps via
  `debug_dir`.
- [PDF backends](how-to/pdf-backends.md) - Chromium (default) and the
  experimental WeasyPrint backend.
- [Composed documents](how-to/composed-documents.md) - sections, charts, KPIs,
  crosstabs, images, watermarks and the table of contents.
- [Text for AI/RAG](how-to/text-exports.md) - plain text, Markdown, JSON, JSONL,
  Parquet, DOCX and the `Report` facade.
- [Signing reports](how-to/signing-reports.md) - HMAC seal, key rotation and key
  permissions.
- [Custom templates and components](how-to/custom-templates.md) - `template_dir`
  and the bundled macros.

## Operations and security

- [Hardening untrusted input](how-to/hardening-input.md) - operator quotas and
  the outbound host allow-list.
- [CLI recipes](how-to/cli-recipes.md) - common `isis-report` invocations.
- [CI and Docker](how-to/ci-docker.md) - the GitHub Action and the Docker image.
- [Troubleshooting](how-to/troubleshooting.md) - common errors and fixes.
- [Migration hub](migration.md) - overview of every migration path, guide and helper.
- [JasperReports migration](jasper-migration.md) - porting a Jasper report.
- [Python report-library migration](python-migration.md) - moving from ReportLab, WeasyPrint or fpdf2, with the PDF comparison helper.
- [Agent skill](agent-skill.md) - the bundled `SKILL.md` for coding agents.
- [MCP server](how-to/mcp.md) - stdio JSON-RPC server (`isis-report mcp` / `isis-report-mcp`) for agent clients.

## Background

- [Native XLSX core](explanation/native-xlsx-core.md) - how the optional Rust
  core speeds up XLSX and when openpyxl is used instead.

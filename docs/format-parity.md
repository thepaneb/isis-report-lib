# Output format parity

This matrix summarizes what the **same report payload** produces across output
formats. It is a product/reference guide, not a conformance contract: when a
cell says *Partial*, read the note.

Legend: **Yes** supported, **Partial** supported with limits, **No** not
supported, **N/A** not applicable.

## Formats

| Format | Primary API / CLI | Needs browser | Typical use |
|---|---|---:|---|
| HTML | `render_html` / `isis-report render` | No | Preview, email/template base, embedding |
| PDF | `generate_pdf` / `isis-report generate --format pdf` | Yes (default Playwright/Chromium) | Print/archive/distribution |
| XLSX | `generate_xlsx` / `--format xlsx` | No | Spreadsheet analysis/editing |
| CSV | `generate_csv` / `--format csv` | No | Data interchange/import |
| Markdown | `generate_markdown` / `--format markdown` | No | Docs, PRs, plain-text workflows |
| JSON | `generate_json` / `--format json` | No | Machine consumption |
| JSONL | `generate_jsonl` / `--format jsonl` | No | Streaming/line-oriented ingestion |
| DOCX | `generate_docx` / `--format docx` | No | Editable document handoff |
| Text | `render_text` / `--format text` | No | LLM/RAG/plain-text indexing |
| Parquet | `write_parquet` / `--format parquet` | No | Columnar analytics interchange |

## Content and layout

| Capability | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Tabular rows/columns | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Hierarchical groups/detail tables | Yes | Yes | Yes | Partial | Partial | Yes | Yes | Partial | Partial | Partial |
| Aggregates / summary | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Partial |
| Locale-aware value formatting | Yes | Yes | Partial | Yes | Yes | Partial | Partial | Partial | Yes | Partial |
| `missing_text` / substitutions | Yes | Yes | Yes | Yes | Yes | Partial | Partial | Yes | Yes | Partial |
| Conditional cell/row rules | Yes | Yes | Partial | No | No | No | No | Partial | No | No |
| Color scale / data bars | Yes | Yes | Partial | No | No | No | No | No | No | No |
| Images (data URI) | Yes | Yes | No | No | No | No | No | Partial | No | No |
| Footnotes / source notes | Yes | Yes | Yes | Yes | Yes | Partial | Partial | Yes | Yes | No |
| Markdown in cells (`markdown: true`) | Yes | Yes | No | No | No | No | No | Partial | Partial | No |

Notes:
- *Partial* for hierarchical/grouped exports means content is flattened or represented as tables/records, not as the original visual hierarchy.
- JSON/JSONL preserve structured values; locale-formatted display strings are format-specific.
- XLSX supports rich table styling/formulas/data bars in supported paths; not every visual HTML effect has a spreadsheet equivalent.

## Sections and rich content

| Capability | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Composed sections (`table/text/kpi/chart/crosstab/image/toc/html`) | Yes | Yes | Partial | Partial | Partial | Yes | Yes | Partial | Partial | Partial |
| Charts (SVG in HTML/PDF) | Yes | Yes | Partial | No | No | Partial | Partial | Partial | No | No |
| Native Excel charts | N/A | N/A | Partial | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| TOC / bookmarks | Yes | Yes | No | No | No | No | No | Partial | No | No |
| Watermark | Yes | Yes | No | No | No | No | No | No | No | No |

Notes:
- *Partial* for sections in non-PDF formats means the section data is exported in a format-appropriate form (tables/rows/text), not as a paginated composed document.
- Native Excel charts depend on chart/capability support (`openpyxl`/native path).

## Document/security features

| Capability | HTML | PDF | XLSX | CSV | Markdown | JSON | JSONL | DOCX | Text | Parquet |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Page size/orientation/margins | N/A | Yes | Partial | N/A | N/A | N/A | N/A | Partial | N/A | N/A |
| Print setup (repeat header/fit/landscape) | N/A | Partial | Yes | N/A | N/A | N/A | N/A | Partial | N/A | N/A |
| Bookmarks / outline | Partial | Yes | No | No | No | No | No | Partial | No | No |
| PDF metadata / PDF/A / PDF/UA | N/A | Yes | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Signature / encryption | N/A | Yes | No | No | No | No | No | No | No | No |
| Allowed-host/resource policy | Yes | Yes | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Formula-injection guard | N/A | N/A | Yes | Yes | N/A | N/A | N/A | Partial | N/A | N/A |

## Format-specific notes

| Area | Notes |
|---|---|
| PDF/HTML | Reference visual outputs. HTML is sanitized; PDF uses the same rendered report plus page/print features. |
| XLSX | Data-oriented workbook output. Supports table structure, summaries, number/date formats, formula injection guards, and selected visual features (e.g. data bars/cell styles/print setup) where implemented. Native charts depend on chart type/capability. |
| CSV | Flat interchange output with header/rows and formula-injection guard. No styling, images, charts, or composed visual layout. |
| Markdown | Readable plain-text tables/sections. No styling or executable/rich layout semantics. |
| JSON/JSONL | Structured machine outputs. Preserve payload/result structure better than visual formats; JSONL is line-oriented for streaming/ingestion. |
| DOCX | Editable document output. Supports report content in document form; visual parity with HTML/PDF is partial. |
| Text | Sanitized visible-text projection for LLM/RAG/search. No layout/styling/media semantics. |
| Parquet | Columnar data export for analytics. No visual/report-layout semantics. |

## How to use this matrix

- Treat **PDF/HTML** as the visual reference outputs.
- Treat **XLSX/CSV/JSON/JSONL/Parquet** as data exchange outputs (with format-specific affordances).
- Treat **Text** as an LLM/RAG projection (visible content, sanitized).
- When adding a feature, define its behavior for each target format or mark it explicitly as not supported.

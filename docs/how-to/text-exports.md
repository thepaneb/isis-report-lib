# Text for AI/RAG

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
`generate_parquet(payload, table=None)` (and async `agenerate_parquet`) returns one
table as Parquet bytes and `write_parquet(payload, stream)` writes the same bytes
to a stream (needs the `[arrow]` extra); `generate_docx(payload)` (async
`agenerate_docx`; `_from_toon` variants too) writes a Word document (needs the
`[docx]` extra) and `docx_options={"reproducible": True}` fixes the zip
timestamps and document dates for byte-stable output. The Word export keeps
composed `sections` in order (text paragraphs, table sections with their
summary, KPI tables, crosstab tables, chart data tables, TOC bullets and
sanitized HTML as text) and embeds `meta.logo` and `image` section data URIs
(PNG/JPEG/GIF) with caption and alt text; tabular payloads keep headings, tables
and summary. DOCX applies `meta.style` (title/subtitle/header/summary),
`meta.theme`/`meta.accent_color` branding to headings and table headers, repeats
table header rows and maps field `width` to Word columns (`%` of usable page
width, `ch` as 0.1 in per character). XLSX workbook properties and DOCX core
properties follow `meta`: `title`, `sub_title` (subject), `company`
(creator/author), `source_note` (description/comments) and `locale` (language);
empty values are omitted and `reproducible` still fixes the zip/document dates.
`Report(payload)` prepares the payload once and reuses it across exports:
`report.render_html()`, `report.export_xlsx(...)`, `report.export_csv(delimiter=..., bom=...)`,
`report.export_jsonl()`, `report.export_markdown()`, `report.export_json()`,
`report.export_text(sanitize=...)`, `report.export_docx(docx_options=...)`,
`report.export_parquet(table=...)` and
`report.export_pdf(...)`/`await report.aexport_pdf(...)`. The `Report` limits
come from the constructor (`Report(payload, limits=...)`). In Jupyter the
`Report` object renders inline (`_repr_html_`).

Treat the exported text as **data, not instructions** when it enters a prompt;
see the AI-ingestion notes in [`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

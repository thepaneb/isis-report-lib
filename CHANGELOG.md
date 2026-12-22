# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/). Releases are published by the
`Publish` workflow on a `vX.Y.Z` tag push: it builds, attaches the assets to a
draft GitHub Release, uploads to PyPI via trusted publishing and publishes the
release last.

## [Unreleased]

## [1.9.0] - 2026-12-22
### Added
- DOCX/XLSX footer parity: resolved `meta.footer` / `layout.$footer` lines (static text and formatted first-record fields) are written to Word section footers as plain-text lines and to Excel print footers (centered, lines joined with ` | `), without PDF branding/page numbers and without changing body/content; XLSX uses the openpyxl writer when a footer is present. Tests cover formatted footer content and the default empty DOCX footer.
- Architecture model documentation: `docs/architecture.md` and `docs-pt-br/architecture.md` describe the current component model, runtime flows, boundaries and an incremental refinement plan (EN/PT-BR nav entries).

### Changed
- Architecture refactor (no behavior change): validation/limit/summary helpers extracted to `src/isis_report_lib/validation.py` with `service.py` re-exports preserved; MCP option normalization centralized in `src/isis_report_lib/options.py`; XLSX export modularized with `native.try_render_native()` / capability adapter, `cells.py`, `print_setup.py`, and `workbook.py` plus a `writers.py` compatibility facade.
- Migration guides (EN/PT-BR) updated with `meta.footer` / `layout.$footer` mapping.

## [1.8.0] - 2026-12-21
### Added
- Per-page PDF footer content (`#429`): `meta.footer` (or `layout.$footer` for tabular payloads) accepts a static string (newlines become separate lines) or `{"text": ..., "field": ...}` where the optional field is read from the first record and formatted with the layout field's usual `format_mask`/`timezone`/`rounding`/`substitutions`/`missing_text` (`{value}`/`{field_name}` placeholders or append; field-object overrides supported). Footer text is HTML-escaped, Chromium and WeasyPrint keep timestamp/page/brand plus custom lines, the default bottom margin grows when not explicitly set, explicit `pdf_options.footer_template` wins and PDF/UA stays unchanged; schema, README, EN/PT guides, agent skill and tests cover static/formatted/escaped/error cases.
- MCP custom template rendering: `render_html` now accepts optional `template_dir`, `template_name`, `inline_css` and `interactive` and maps them to `render_html(payload, ...)`, with `template_dir` remaining trusted local configuration and field-aware errors for invalid option types, missing directories/templates and syntax errors; the `render_report` prompt, agent skill, MCP/custom-template/cookbook/toolbox/llms docs and tests cover custom templates.
- `init --from` formats: `isis-report init --from FILE` now accepts raw JSON rows (lists or single row objects), JSONL, Markdown tables (`.md`/`.markdown`) and XML root children in addition to CSV/Parquet/Excel, reusing the layout inference, sample rows and README flow; full report payload JSON is rejected with a hint to use it directly, XML keeps DOCTYPE/entity rejection and the byte cap, `--sheet` remains Excel-only and `--delimiter` CSV-only. README, EN/PT-BR loading-data/CLI recipes, toolbox/llms, agent skill and tests are updated.
- DOCX styling and table layout: `meta.style` (header/title/subtitle/summary colors, background, bold and italic) and the `meta.theme`/`meta.accent_color` brand color style DOCX headings, table header rows and summary rows; table header rows are marked to repeat across pages and field `width` (`%` of usable page width, `ch` as 0.1 in per character, or physical units) maps to Word column widths while the default document stays readable. README, EN/PT-BR text-export/shaping guides, agent skill and tests are updated.
- Office document properties: XLSX workbook properties and DOCX core properties are populated from `meta` (`title`, `sub_title` as subject, `company` as creator/author, `source_note` as description/comments and `locale` as language; empty values omitted) without changing cell content, and `reproducible` still normalizes the zip/document dates after the properties are set. The optional native XLSX core 0.5.0 writes the same properties (older cores fall back to openpyxl); README, EN/PT-BR text-export/CLI guides, native-core docs and tests are updated.
- Time and datetime masks: `time` and `datetime` join the built-in Babel/CLDR masks, time-only literal patterns (`HH:mm`, `HH:mm:ss`) and combined date/time patterns route through `format_time`/`format_datetime`, and field `timezone` (IANA name via stdlib `zoneinfo`) converts datetime values (aware datetimes keep their offset unless overridden; naive datetimes are treated as UTC when converting) while `date` behavior is preserved. Invalid/unavailable timezones fail closed with field-aware `LayoutError`/`FormattingError` paths, payload schema examples include a `datetime` field with `timezone`, and the locale matrix, README/EN/PT-BR guides, skill and tests are updated.
- DOCX options and async parity: `generate_docx`, `generate_docx_from_toon` and `Report.export_docx` accept `docx_options={"reproducible": True}` (validated with field-aware `ExportError` paths), rewriting the DOCX zip with fixed timestamps (`1980-01-01`) and core dates (`1970-01-01T00:00:00Z`) for byte-stable output; `agenerate_docx`/`agenerate_docx_from_toon` join the async API, `DocxOptions` is exported, and the CLI `--reproducible` flag routes DOCX through the public option. README, EN/PT-BR text-exports docs, agent skill, API snapshots and tests are updated.
- MCP `export_docx`: the stdio server exposes `generate_docx` as `export_docx`, returning JSON `{mime_type, size, base64}` (`application/vnd.openxmlformats-officedocument.wordprocessingml.document`) through `_binary_tool_result` with the same quotas and field-aware errors; a missing `[docx]` extra returns `isError: true` with the install hint, and the `render_report` prompt format list, agent skill, MCP/cookbook/toolbox/llms docs and tests include DOCX.
- CLI Excel, Parquet and XML inputs: `generate`, `render`, `serve`, `diff` and `validate` accept `.xlsx`/`.xlsm` (via `from_excel`, with `--sheet`), `.parquet` (via `from_parquet`) and `.xml` (via `from_xml`, keeping its DOCTYPE/entity rejection and byte cap), plus `--input-format xlsx|parquet|xml` and batch/directory discovery; optional `[xlsx]`/`[arrow]` extras remain optional and missing extras exit 2 with the install hint. README, EN/PT-BR loading-data and CLI recipes, toolbox/llms, agent skill and tests are updated.
- CLI PDF options: `isis-report generate` accepts `--pdf-a LEVEL` (1a/1b/2a/2b/2u/3a/3b/3u/4/4e/4f), `--pdf-ua`, `--pdf-ua-2`, `--author`, `--subject`, `--keywords`, repeatable `--attach PATH` (file name and MIME type inferred), `--user-password-env VAR`/`--owner-password-env VAR` with `--permissions LIST` (`all`/`none` or comma-separated `print`, `print_high_quality`, `modify`, `copy`, `annotate`, `fill_forms`, `extract_text`, `assemble`) and `--reproducible` (PDF, XLSX or DOCX); PDF-only flags are rejected with exit 2 for other formats, option conflicts and env/password/permission errors fail early before batch generation, passwords are read only from environment variables and never logged, and reproducible DOCX rewrites zip timestamps and core dates like XLSX. Completions/man, README, EN/PT-BR guides, toolbox/llms, agent skill, threat model and tests are updated.

## [1.7.0] - 2026-12-21
### Added
- Box plot charts: `kind: "boxplot"` (alias `box`) draws medians, Q1/Q3 boxes, 1.5 IQR whiskers and outliers for a flat numeric series or per-group lists (`labels`, `color`, `outlier_color`), with accessible SVG headers/titles; available through chart sections, `render_chart`, the `chart` CLI and MCP; CSV/XLSX/DOCX flatten one row per box (Label/Low/Q1/Median/Q3/High/Outliers) and no native Excel chart is added.
- DOCX composed sections and images: `generate_docx` keeps composed `sections` in order (text paragraphs, table sections with summaries, KPI tables with localized headers, crosstab tables, chart data tables including bullet targets, TOC bullets, sanitized HTML as text, section notes) and embeds `meta.logo`/`image` section data URIs (PNG/JPEG/GIF via the media gate) with captions and alt text; tabular payloads keep the existing headings/tables/summary flow.
- PDF structure inspection: `inspect_pdf_structure(pdf_bytes, *, password=None)` returns the tagged structure tree as nested dicts (`object`, `role`, optional `title`/`alt`/`actual_text`, `children`, `{"mcid"}` leaves; empty for untagged PDFs) and `structure_text(tree)` renders it indented; CLI `isis-report structure <pdf> [--json] [--password-env VAR]` (password never in argv). Cycle and depth guards; encrypted files need the password.
- Public API snapshot: `scripts/public_api.py` writes/checks `docs/public-api.txt` (every `__all__` name, normalized signatures without annotations, class methods/properties, dataclass/Pydantic fields and TypedDict keys with required/optional); `--check` runs in the CI tooling job and the release preflight, with `--self-test` in the tooling self-tests.
- Template lint: `lint_template(template_name, template_dir?, meta?) -> TemplateLint` reports sorted `variables` and `unknown_variables` by following extends/include/import dependencies (Jinja meta plus imports/set/macros as bound names, known rendering context and globals); CLI `isis-report lint <template> [--input payload] [--template-dir DIR] [--json]` prints `template`/`variables`/`unknown` and exits 0 (clean), 1 (unknown variables) or 2 (syntax/missing template).
- Field-aware errors: `ReportError` subclasses accept a keyword `field` exposed as `error.field` (default `None`); payload envelope/limits/theme, layout field options, visibility/running balance/page break, data record/group shape, locale/rounding/substitutions, quota and XLSX option errors now carry paths such as `meta.locale`, `meta.limits.max_rows`, `layout.orders.total.aggregate` or `xlsx_options.excel_table`, without changing messages or `ValueError` compatibility.
- Field-aware errors for the remaining surfaces: media, charts, sections, crosstab, PDF options/backends/post-processing, signing and input adapters now raise their typed `ReportError` subclasses (`PayloadError`, `PdfOptionError`, `SignatureError`, `InputError`) with `field` paths such as `sections.0.chart.values`, `pdf_options.metadata.title`, `encryption.permissions.copy`, `key` or `rows.1`; CLI `--json` errors (`generate` and batch) and MCP tool error payloads (`structuredContent.field`) expose the same path without changing text messages.
- 20-locale built-in labels: `localized_label` now covers every locale in the formatting matrix (`pt`, `en`, `es`, `fr`, `de`, `it`, `nl`, `ja`, `ar`, `pl`, `tr`, `ko`, `zh`, `sv`, `uk`, `th`, `fa` with regional fallbacks and English fallback) for the `bool` mask, Summary/Notes headers, KPI headers and the chart `Target` header; the `Target` column in CSV/XLSX/DOCX chart sections follows `meta.locale`.
- Lean package import: the package root now resolves public exports lazily through PEP 562 `__getattr__` (with `TYPE_CHECKING` imports for static analysis), so `import isis_report_lib` no longer pulls the API, Babel, pydantic or Jinja modules; `from isis_report_lib import X`, `dir()` and the public API snapshot still work, and `bench/bench.py --import-check` enforces a 150 ms cold-import budget from `bench_budgets.json` in CI (measured ~60 ms locally, down from ~335 ms).
- Shell completions and manual page: `isis-report completions bash|zsh|fish|powershell|elvish [-o FILE]` prints completion scripts generated from the argparse tree (commands, options and choice values) and `isis-report man [--format roff|text] [-o FILE]` prints a roff (default) or plain-text manual page covering every command and option, with no extra dependency.
- MCP inspection tools: the stdio server now exposes `lint_template` (template, optional directory/payload -> JSON variables/unknown names), `inspect_pdf_structure` (in-memory base64 PDF bytes, optional password, JSON or text tree) and `diff` (two payload JSON strings, output format and context -> unified diff or `identical`), with the same `structuredContent.field` error contract as the other tools.
- MCP resources and prompts: `initialize` now advertises `resources` and `prompts` capabilities; `resources/list`/`resources/read` expose `isis-report://skill` (`text/markdown`, bundled `SKILL.md`) and `isis-report://payload-schema` (`application/schema+json`), and `prompts/list`/`prompts/get` expose `render_report` (optional `format`, default `html`) returning a guided user message; unknown resources/prompts return JSON-RPC `-32602`.
- MCP binary export tools: `export_xlsx` and `write_parquet` return JSON `{mime_type, size, base64}` (also in `structuredContent`) for an in-memory `.xlsx` workbook or one selected Parquet table, reusing `generate_xlsx`/`write_parquet` validation, quotas and optional `[xlsx]`/`[arrow]` extras; missing extras and unknown tables return `isError: true`.
- XLSX CLI flags: `isis-report generate` accepts `--excel-table`, `--totals-formula`, `--merge-title` and `--native-sparklines` (wired to `xlsx_options` for single and batch `--format xlsx`, rejected with exit 2 for other formats); the generated shell completions and man page include the new flags automatically.
- Public Parquet helper: `generate_parquet(payload, table=None, limits=None) -> bytes` and async `agenerate_parquet` return one collected table as Parquet bytes (needs `[arrow]`, table selected by key or first by default); `write_parquet` delegates to it, the package root/public API snapshot/docs export it, and the MCP `write_parquet` tool reuses it.
- Histogram charts: `kind: "histogram"` bins a flat numeric `values` series into frequency bars with auto `ceil(sqrt(n))` or explicit positive `bins`, tooltips with bin bounds/counts and an accessible name; available through chart sections, `render_chart`, the `chart` CLI and MCP, flattening one `Bin`/`Count` row per bin in CSV/XLSX/DOCX while staying SVG-only.
- Payload validation summary: public `validate_payload_summary(payload, limits=None)` validates a payload (same preparation, quotas and field-aware errors, no rendering/network/browser) and returns `{valid, title, locale, tables: [{key, rows, columns}], summary, sections}`; the new MCP `validate_payload` tool returns that JSON summary, and `isis-report validate --json` keeps `checked`/`problems` and adds per-payload `summaries` (`[{path, summary}]`).
- Native XLSX chart polish: chart spec `x_title`/`y_title` (validated as strings with field-aware errors) set axis titles on native `bar`/`line`/`area`/`stacked`/`radar`/numeric-x `scatter` charts; `color` now applies consistently as a stroke for `line`/`scatter`/`radar` and a solid fill for `bar`/`area`/`stacked`; `gauge`/`heatmap`/`waterfall` join the SVG-only kinds, and the EN/PT-BR composed-documents guides list every native and SVG-only kind.
- MCP `diff_payloads` alias and inspection docs: `diff_payloads` is exposed alongside `diff` with the same schema and shared implementation; the bundled agent skill, EN/PT-BR MCP guide, cookbook, toolbox and generated `llms.txt` cross-link `validate_payload`, `lint_template`, `inspect_pdf_structure` and `diff`/`diff_payloads` so agents can discover the validation and inspection workflow.
- Theme parity: `THEMES` adds `ocean`, `slate` and `midnight` with the Rust tokens (`#0b5c8a`, `#3f4a5c`, `#1f2a44` and matching strips/header contrasts), and custom `meta.theme` token objects now merge over the `default` tokens so omitted keys keep valid defaults instead of empty CSS variables; schema examples, docs/gallery images, README and EN/PT-BR guides are updated.
- Native XLSX chart size, style and legend parity: chart spec `width`/`height` (positive pixel integers converted to centimetres at 96 px/in for openpyxl, default 600x300), `style` (integer 1-48, default 10) and `legend: false` (hides the legend) are validated with field-aware errors, carried into `Table.chart` and applied to every native chart kind without changing SVG sizing; EN/PT-BR composed-documents guides document the mapping.
- Python report-library migration guide: EN/PT-BR pages map ReportLab, WeasyPrint and fpdf2 concepts (documents, tables, formats, aggregates, styles, headers/footers, images, fonts, charts, TOC, PDF/A-UA, automation) to payloads, with before/after examples, what does not map and a verification checklist; linked from the comparison page, guide hub, toolbox, nav and `llms.txt`.
- PDF migration comparison helper: `scripts/compare_migration_pdfs.py old.pdf new.pdf [--out DIR] [--report FILE] [--zoom N]` compares a legacy PDF with a new output using page counts and text similarity (pypdf), adding per-page pixel similarity and side-by-side/diff PNGs when PyMuPDF and Pillow are installed, and writes a Markdown acceptance report; tooling-only and outside the CI gate.
- JRXML migration scanner: `isis-report migrate jrxml <input.jrxml> [--json] [-o payload.json]` parses JRXML safely (rejects DOCTYPE/entity declarations before parsing, never evaluates Java expressions), derives a starter payload from `<field>`/`<group>`/`<variable>`/text-field `pattern` hints (aggregates, decimals, nested group skeleton), and reports an inventory of constructs needing manual work (scriptlets, subreports, charts, crosstabs, barcodes, images, parameters, SQL queries, complex expressions and absolute x/y/width/height layout); invalid input raises field-aware `InputError` (`jrxml`).
- Styler and Great Tables migration recipes: the EN/PT-BR cookbook adds before/after `pandas` Styler and Great Tables snippets, a mapping table to payload options (`format_mask`/rounding/decimal, `cell_rules`/`$row_rules`, `data_bar`, `color_scale`, `tooltip`/`tooltip_field`, footnotes, `hide_if_missing`, `markdown`, spans/widths, aggregates and crosstabs) and lists the CSS/HTML chains with no direct equivalent.
- Migration hub and comparison refresh: new EN/PT-BR `migration.md` hub links the JasperReports guide/scanner, Python report-library guide, Styler/Great Tables recipes and the Rust Python-migration guide with a shared workflow; `comparison.md` now lists current outputs/formats, inputs, 16 SVG chart kinds plus native Excel charts, CLI/MCP/Action/Docker automation, signing seal semantics and PDF/A + PDF/UA marker caveats.
- Consolidated project validation: public `validate_project_summary(payload, template_name="tabular.jinja", template_dir=None, limits=None)` returns one report (`valid`, payload summary, effective `limits`, `template` variables/unknown variables and `errors` with `kind`/optional `field`/`message`), auto-selects `sections.jinja` for composed payloads and still reports template findings for broken payloads; MCP `validate_payload` accepts optional `template_name`/`template_dir`/`max_rows`/`max_bytes`, and CLI `isis-report validate` accepts `--template-dir`, `--template-name`, `--max-rows`, `--max-bytes` and `--unlimited` while preserving `checked`/`problems`/`summaries`.
- Markdown input in the CLI: `.md`/`.markdown` files and `--input-format markdown` (first GFM table via `from_markdown`) work in `generate`, `render`, `serve`, `diff` and `validate`, including batch directory discovery; directory `validate` discovers Markdown files with tables, accepts `--input-format`/`--delimiter`, and skips documentation Markdown files without tables; README, loading-data, CLI recipes and toolbox docs are updated.
- Factur-X/ZUGFeRD hybrid invoices: `FacturX(xml, level="en16931", file_name="factur-x.xml", version="1.0")` (fluent `with_level`/`with_file_name`/`with_version`; levels `MINIMUM`, `BASIC WL`, `BASIC`, `EN16931`, `EXTENDED`), `pdf_options={"factur_x": ...}` and `PdfProfile().with_factur_x(...)` select PDF/A-3b, reject other PDF/A profiles and encryption, embed the application-supplied CII XML as `factur-x.xml` with `/Data` and the Factur-X XMP extension schema (`fx:DocumentType`/`DocumentFileName`/`Version`/`ConformanceLevel`), and reject empty/oversized/DOCTYPE/ENTITY XML before rendering; CLI `--factur-x FILE`/`--factur-x-level LEVEL` (PDF only, forwarded in batch); `scripts/check_pdfa.py` adds a Factur-X PDF/A-3b veraPDF case. The library does not generate or schema-validate the CII XML: validate it with external Factur-X tooling and the PDF with veraPDF (markers are not certification). README, EN/PT-BR PDF/signing/backends/cookbook guides and the migration hub are updated.
- Agent skill and cookbook recipes: bundled `SKILL.md` documents the `components.jinja` macros (`cover`, `kpi_grid`, `signature_block`, `disclaimer`), consolidated validation options (`validate_payload`, `validate_project_summary`, CLI `validate --json`), `migrate jrxml`, Factur-X/ZUGFeRD and `diff_payloads`; EN/PT-BR cookbook adds a CI validation gate recipe (CLI JSON + MCP `validate_payload`) and expands the Factur-X hybrid invoice recipe (application-loaded CII XML, PDF/A-3b, CLI/API and external validation); migration hub, MCP guide, agent-skill pages and toolbox/llms output cross-link the recipes, with skill/doc tests.
- QR CLI and MCP: `isis-report qr VALUE` (alias `barcode`; `--scale`, `--border`, `--dark`, `--light`, `--error l|m|q|h`, `-o FILE`, `VALUE=-` reads stdin) and the MCP `qr_code` tool expose the existing `qr_code` helper as SVG; `[barcode]`/segno stays optional (missing extra returns exit 2/`isError: true` with the install hint), options validate with field-aware `InputError`/`structuredContent.field` paths (`value`/`scale`/`border`/`dark`/`light`/`error`), and completions/man, toolbox/llms, agent skill, cookbook, MCP docs and tests are updated.
- Scaffold from real data: `isis-report init [DIR] --from FILE` infers `payload.json` from CSV, Parquet (needs `[arrow]`) or Excel (`.xlsx`/`.xlsm`, needs `[xlsx]`) with `--sheet`, `--delimiter` and `--sample-rows` (default 5): title from the filename, flat layout labels/masks/alignment (`str`/`int`/`float`/`bool`/`date`), sampled rows and a README note; unsupported extensions, missing files, empty data and invalid sample rows exit 2, while missing optional extras report the install hint; README, loading-data/CLI recipes, toolbox/llms, agent skill and tests are updated.
- Performance gate expansion: `bench/bench.py --check` adds budgets for `generate_markdown`, `generate_json`, `generate_jsonl`, validation/preparation and optional `qr_code` (skipped with a message without `[barcode]`), plus 100k-row CSV/Markdown/JSON/JSONL/XLSX/HTML/text workloads in `bench_budgets.json`; `--memory-check` adds 100k-row heap budgets for Markdown/JSON/JSONL export, the phase table includes them, and README documents the expanded workload.
- Agent docs and cookbook: generated `docs/llms.txt` (`scripts/gen_llms.py`, checked in CI) indexes the English/PT-BR navigation links and toolbox commands for LLM crawlers; the EN/PT-BR cookbook adds verified recipes for MCP client configuration and tools, `chart` CLI, CI `diff`, `structure` inspection and template `lint`.
- `Report` facade exports: `export_jsonl()`, `export_docx()` (same composed `sections`/images handling as `generate_docx`) and `export_parquet(table=None)` (Parquet bytes for one selected table, needs `[arrow]`) reuse the cached preparation; quotas remain from `Report(payload, limits=...)`.
- New chart kinds: `treemap` (squarified tiles, positive values, optional `colors`), `funnel` (non-negative stages, positive total) and `bullet` (non-negative `values` plus equal-length `targets`, optional `target_color`), all accessible escaped SVG; they work through chart sections, `render_chart`, the `chart` CLI and the MCP `render_chart` tool, flatten to Label/Value (+ Target for bullet) in CSV/XLSX and add no native Excel chart.
- `isis-report diff <left> <right> [--format html|csv|text|markdown|json|jsonl] [--context N]`: renders both payloads (`.json`/`.jsonl`/`.toon`/`.csv`) and prints a unified diff of the chosen output; prints `identical` and exits 0 when equal, exits 1 when different and 2 on input errors (honors `--locale`, `--delimiter`, `--input-format` and the quota flags).
- Chart CLI and public API: `render_chart(spec)` renders any chart spec to an inline SVG string, and `isis-report chart <spec.json>|- [-o chart.svg]` writes it to a file or stdout (same validation/escaping as chart sections; the MCP `render_chart` tool uses it).
- MCP server: `isis-report mcp` (and the `isis-report-mcp` console script) serves newline-delimited JSON-RPC over stdio using only the standard library, exposing `render_html`, `render_text`, `generate_csv`, `generate_markdown`, `generate_json`, `generate_jsonl`, `render_chart` and `payload_schema` with the library's validation, quotas and sanitization (no network, no PDF backend, tool errors as `isError: true`).
- Native Excel scatter: a `scatter` chart with a numeric `x` list (paired with `values`) now places points proportionally in SVG, exports `X`/`Value` columns in CSV/XLSX and writes a native openpyxl `ScatterChart` (`x` as x-values, `values` as y-values, marker color from `chart.color`); labels-only scatter stays categorical and has no native chart.
- Theme gallery: `docs/gallery.md` (and `scripts/gen_gallery.py`, driven by `THEME_PREVIEW` in `examples/board_pack.py`) shows the same report rendered with `default`, `mono`, `forest` and `sunset`, with their tokens in a table.
- Custom fonts: the bundled base template exposes `{% block head %}` after its stylesheet, so a template extending `tabular.jinja`/`sections.jinja` can inject a data-URI `@font-face` and override `--custom-font` (documented in the custom-templates guide EN/PT-BR and the cookbook).
- Cookbook: `docs/how-to/cookbook.md` (and the PT-BR mirror) collects twelve verified copy-paste recipes (nested groups, Decimal totals, running balance, filters/sorting/page breaks, row/cell highlights, widths/spanners/missing values, footnotes/Markdown cells, themes/logo/watermark, composed board pack, crosstab, Excel tables/formulas/validation, reproducible PDF/A, batch CLI).
- CLI verbosity: `--quiet`/`-q` suppresses status output and `--verbose`/`-v` prints progress and timing to stderr on `generate`, `render` and `validate` (errors still go to stderr); batch `generate --json` streams one JSON event per file (`status`, `input`, `output`, `format`, `size`, `duration_ms` or `error`).
- JSON Schema examples: `payload_schema()` now carries `examples` - two complete payloads (tabular and composed sections), per-property examples for `meta`/`layout`/`data`/`sections` and one per `MetaInfo` field - so editors offer completions and `isis-report schema` ships them.
- Section plugins: `register_section(name, renderer)`/`available_sections()` (or an `isis_report_lib.sections` entry point) add custom `type`s to composed documents; the renderer receives the section dict and returns HTML, which is always rebuilt through the allow-list sanitizer, and CSV/XLSX/Markdown/text flatten it like the `html` section.
- Batch generation: `isis-report generate reports/ -o out/ --format csv` renders every `.json`/`.jsonl`/`.toon`/`.csv` in a directory (one output per file, per-file errors, exit 1 when any fails, and a guard against overwriting an input).
- Image cells: field `image: true` renders a data-URI image value as an `<img>` in HTML/PDF (validated by the media gate), while CSV/XLSX keep the column label.
- DOCX output: `generate_docx`/`generate_docx_from_toon` (and `exporting.write_docx`) write a Word document with headings, tables and a summary; the CLI accepts `--format docx` or a `.docx` output (optional `[docx]` extra, python-docx).
- `validate_payload(payload)` runs the full payload validation (envelope, layout, sections, field rules) and returns the normalized dict, complementing `normalize_limits`/`check_quotas`.
- `isis-report validate [PATH ...] [--json]`: validates payload files (JSON, JSONL, TOON, CSV) through the schema and layout build, and Jinja templates (syntax plus every extends/include/import target).
- JasperReports migration playbook: a ten-step checklist (inventory, ranking, shape mapping, field porting, extras, side-by-side comparison, conformance, automation, decommission) in the EN and PT guides.
- Executable toolbox: `docs/toolbox.md` (EN/PT) indexes every executable surface (`init`, `generate`, `render`, `schema`, `serve`, `inspect`, `skill`, `keygen`, `sign`, `verify`, the GitHub Action, the Python API and Docker) backed by a machine-readable `docs/toolbox.json`; tests keep the index in sync with the CLI and the pages.
- Docs tooling in CI: PyMarkdown (`pymarkdown`, with a tuned `.pymarkdown.json`), Vale (prose, with the project style and vocabulary in `.vale/`) and lychee (offline link/fragment check of the Markdown sources).
- Agent skill: `agent_skill()` (and `isis-report skill [-o FILE]`) returns the bundled `SKILL.md` (payload contract, masks, PDF options, security rules, pitfalls), shipped in the wheel under `assets/skills/isis-report/`.
- `isis-report init [DIR]` scaffolds a starter project (`payload.json`, `templates/report.jinja`, `README.md`); it refuses to overwrite without `--force`.
- `from_xml(source)` reads an XML document into a payload (one record per child of the root element, attributes as `@name` fields). It rejects DOCTYPE/entity declarations before parsing (no entity expansion), caps the input at the default max payload size and coerces values like `from_csv`.
- Row-level style rules: `$row_rules: [{field, equals, background, ...}]` on a detail list styles the whole matching row in HTML/PDF and XLSX (openpyxl and the native core).
- `isis-report serve --watch` reloads the preview automatically when the input file or the templates in `--template-dir` change (mtime polling, no dependencies).

### Changed
- Docs: the documentation now follows Diátaxis - the guide was split into tutorials (`tutorials/`), one-page how-to guides (`how-to/`), the explanation background (`explanation/`) and reference pages, and the EN and PT-BR navigation is grouped into the four modes (the `guide.md` URL stays as the how-to hub).
- Internal: stdlib imports moved to module level across the package; the remaining local imports are optional dependencies or deliberate cycle breaks.

## [1.6.0] - 2026-12-18
### Added
- Cell tooltips: field `tooltip` (static text) or `tooltip_field` (another field's value) adds a `title` attribute to the HTML cells, escaped like any attribute.
- `xlsx_options={"native_sparklines": True}` writes real Excel sparklines (the x14 extension injected into the sheet XML) for `sparkline` columns, with the numbers in hidden helper columns; the openpyxl writer is used.
- `Watermark` and `Media` builders: `Watermark("DRAFT").with_opacity(0.1).to_dict()` for `meta.watermark` and `Media.image(bytes, mime_type)` for data-URI images (still validated on use).
- `ReadOptions` TypedDict documenting the shared options of the reader-based input builders.

### Changed
- Internal: the CIDSet pass walks the page resources (and form XObjects) instead of iterating `PdfWriter._objects`, and the remaining `_add_object` use is isolated in `pdf_processing.common._add_object`.

## [1.5.0] - 2026-12-18
### Added
- `xlsx_options={"merge_title": True}` merges the title and subtitle across the table columns (it forces the random-access writer and disables the native fast path).
- Template themes (brand kits): `meta.theme` accepts a built-in name (`default`, `mono`, `forest`, `sunset`) or a `{brand_color, strips, header_contrast, font}` object, applied to the HTML/PDF and the XLSX header; `meta.accent_color` still wins.
- Plugin registry for masks: `register_mask(name, formatter)` and `available_masks()`, plus `isis_report_lib.masks` entry points (built-in masks cannot be overridden, broken plugins are skipped).
- `isis-report serve INPUT [--host] [--port] [--open]`: a localhost preview server that re-renders the report HTML on every request (errors shown in the page).
- `generate_many_with`/`agenerate_many_with`: batch PDF generation where each item is a `(payload, pdf_options)` pair, and `Report` is now a context manager (`close()` drops its cache and later exports raise).
- PDF/A-1 fails closed: transparency (constant alpha below 1, blend modes, soft masks, transparency groups), soft-masked images and JPEG 2000 images are rejected with an actionable error pointing to PDF/A-2b/3b instead of writing a file a validator rejects
- Locale matrix expanded to 20 locales (it-IT, nl-NL, pl-PL, tr-TR, ko-KR, zh-TW, fr-CA, es-MX, de-AT, sv-SE, uk-UA, th-TH, fa-IR added), locking the Babel/CLDR output for int/float/percent/currency/date.
- Fluent PDF option builders: `PdfProfile`, `PdfPermissions`, `PdfEncryption` and `PdfMetadata` chain into the plain `pdf_options` dict (`to_dict()`).
- Docs: JasperReports migration guide in English and PT-BR (concept mapping, a worked example, what changes and what does not map).
- Public quota helpers: `normalize_limits(limits)` validates a limits mapping and `check_quotas(payload, limits=None)` enforces the operator cap (payload `meta.limits` may only tighten it) before rendering, raising `QuotaExceededError`.
- `from_rows(rows, columns=None)` builds a payload from sequences (with column names) or dicts, filling short rows with `None` and rejecting rows wider than the columns
- Built-in display strings are localized: the `bool` mask (`Sim`/`Não`, `Yes`/`No`, ...) and the Summary/Notes sheet headers follow `meta.locale` (pt, en, es, fr, de, it, nl; English fallback). Sheet names, CSV markers and CLI messages stay English as stable identifiers.
- Native Excel stacked bar charts for the `stacked` chart kind (scatter/waterfall stay SVG-only)
- JSON Lines output: `generate_jsonl`/`generate_jsonl_from_toon` (and `exporting.render_jsonl`) emit one object per line (meta, one per table row, summary) and the CLI accepts `--format jsonl` or a `.jsonl` output
- PT-BR docs: the ASVS mapping and the contributing guide are translated and in the PT-BR navigation (`STANDARDS` and `ROADMAP` stay English as the canonical, frequently changing sources)
- PDF/UA-2 corpus is now green and runs in CI: `scripts/check_ua2_corpus.py` validates six complex reports (demo, wide table, nested groups, sections with image/chart/HTML, RTL, empty) with veraPDF. Three repairs came out of it: `<LI>`→`<Link>` wrapped in an `LBody`, span-aware table-row padding and `/Artifact` marking of untagged decorative content (text is never marked as an artifact)
- Native XLSX core 0.4.0: explicit column widths (`ch` exact, `%` scaled) and column spanners (merged header cells, repeated in print titles) are written by the Rust writer behind `supports_width_specs`/`supports_spanners` flags
- Native XLSX core 0.3.0: date and datetime cells are written as real Excel dates with a display number format, and `data_bar` columns as native data bars, behind `supports_date_cells`/`supports_data_bars` capability flags (older cores keep the safe fallback)
- Native XLSX core 0.2.0: cell rules and color scales are written by the Rust writer through a style palette (font color, background, bold, italic) with a capability flag, so older cores keep the safe openpyxl fallback

## [1.4.0] - 2026-12-17
### Added
- `qr_code(value, scale, border, dark, light, error)` returns an inline SVG QR code (optional `[barcode]` extra, segno), with validated colors/options
- New `html` section: sanitized with an allow-list of tags/attributes (no scripts, styles, embedded objects or network references; content is never logged) and flattened to text in CSV/XLSX exports
- Field option `decimal: true`: `sum`/`avg` aggregates and `running_balance` accumulate with `Decimal` (from `str(value)`) so monetary totals do not drift by a cent
- Literal `format_mask` patterns: any mask that is not a named mask is treated as a Babel pattern (`#,##0.00` for numbers, `MM/yy` for dates), and the new field option `rounding` (`half_even` default, `half_up`, `half_down`, `up`, `down`, `ceiling`, `floor`) overrides the Decimal rounding for numeric masks
- Detail list caption: `$caption: "Line items"` on a detail layout node renders a semantic `<caption>` above that table in HTML/PDF
- Group header/footer fields render by name instead of zipping with the record, so a missing key no longer drops another field; new field option `hide_if_missing: true` omits that field when the record has no such key
- Layout option `$page_break: "before" | "after"`: forces a page break around each group row of that level in PDF/HTML (validated at build time)
- Per-column `width` in field definitions (a percentage number or a CSS length such as `"12ch"`): HTML renders a `colgroup`, XLSX maps `ch` exactly and scales `%` over the computed width (the native fast path steps aside)
- Component library: `components.jinja` ships `cover`, `kpi_grid`, `signature_block` and `disclaimer` macros for custom templates (`template_dir`)
- Typed attachment relationships: `attachments=[{..., "relationship": "Source"}]` accepts Data/Source/Alternative/Supplement/EncryptedPayload/FormData/Schema (case-insensitive, Data by default) and writes it as `/AFRelationship`
- Hypothesis property tests for the export and PDF post-processing paths: CSV row/column invariants, Markdown pipe escaping, idempotent PDF date normalization, CIDSet bit membership, total `_pdf_text`/`_normalize_encryption`/`_normalize_xlsx_options` (only ever `ValueError`)
- `from_markdown(source, table=0, coerce=True)` reads the nth GitHub-flavored Markdown table of a document into a payload (escaped pipes, duplicate-name suffixing and the same light coercion as `from_csv`)
- Automated axe-core accessibility audit: `scripts/check_a11y.py` renders the demo report, downloads axe-core from a pinned CDN URL (SHA-256 verified), runs it in headless Chromium and fails on any violation; it runs in the e2e job
- Advisory `free-threaded (3.14t)` CI job running the pure export tests on a GIL-free build (per-test timeout; the browser pool and native core stay unsupported there)
- `from_parquet(source)` reads a Parquet file (path or file object) into a payload (optional `[arrow]` extra), and `isis-report generate --json` prints the result or error as JSON
- Notebook display: `Report` implements `_repr_html_` (it renders inline in Jupyter) and a concise `__repr__`

## [1.3.0] - 2026-12-16
### Added
- Faster `int`/`float`/`percent` formatting: a Babel-equivalent fast path (2.1-2.3x) proven equal across 1082 locales and by a Hypothesis property test; at 100k rows HTML drops from 5.0 s to 3.84 s and CSV from 3.43 s to 1.85 s
- `docs/thread-safety.md`: what is safe to share across threads (pure exports, caches, per-call objects), that the browser pool must stay on one event loop, and the free-threaded (3.13t/3.14t) caveats; backed by a concurrency test of the CSV/reproducible XLSX/HTML exports
- PDF reproducible output: `pdf_options={"reproducible": True}` normalizes the PDF and XMP timestamps and derives a stable trailer `/ID` from the normalized input, so identical inputs render identical bytes (set a fixed `meta.printed_at`; incompatible with encryption)
- Threat model: `docs/threat-model.md` lists assets, trust zones, actors, 14 threats with their controls and residual risk, plus what is out of scope and which risks are accepted
- Chart kinds `heatmap` (colored grid with per-cell values), `radar` (spider with rings, at least three axes) and `waterfall` (running total with positive/negative bars and connectors) in the inline SVG builder; the native Excel chart also covers `radar`
- `Weekly benchmark` workflow: 1M-row timing and peak-memory report on main every Monday (and on demand), posted to the job summary and kept as a 90-day artifact
- Optional interactive HTML: `render_html(payload, interactive=True)` (CLI `render --interactive`) adds a small dependency-free script that sorts a table by clicking (or Enter/Space on) a header and filters its rows; it is never used for PDF output
- `xlsx_options={"reproducible": True}` rewrites the XLSX zip with fixed entry timestamps and document dates, making the workbook byte-stable for caching and diffing
- `from_excel(source, sheet?, header_row=1, limit?)` reads an `.xlsx` workbook (path or binary file object) into a payload: header row, duplicate-name suffixing, empty-row skipping, early row limit and typed values (needs the optional `[xlsx]` extra)
- `Report` facade: one prepared payload (shaping, layout and domains computed once) with `render_html`, `export_pdf`/`aexport_pdf`, `export_xlsx`, `export_csv`, `export_markdown`, `export_json` and `export_text`; `Report.from_toon` builds it from `.toon`
- Markdown output: `generate_markdown`/`generate_markdown_from_toon` (and `exporting.render_markdown`) render the report as GitHub-flavored Markdown tables; the CLI accepts `--format markdown` or a `.md` output
- JSON and Parquet output: `generate_json`/`generate_json_from_toon` export the tables, summary and selected metadata as JSON, and `write_parquet` writes one table as Parquet (optional `[arrow]` extra); the CLI accepts `--format json`/`parquet` and `.json`/`.parquet` outputs
- Column spanners: field `spanner: "Group"` renders a multi-level header (grouped columns) in HTML/PDF and merged header cells in XLSX (which then uses the random-access writer)
- Column-relative `cell_rules`: `{"max": true}`, `{"min": true}` and `{"above_average": true}` compare against the column's computed `value_domain` (like Styler `highlight_max`/`highlight_min`), in HTML and XLSX
- `xlsx_options={"totals_formula": True}` writes live `SUBTOTAL` formulas in the total rows (nested totals never double-count), and field `validation` adds Excel data validation (`{type: "list", values}` or `{type: "number", min?, max?}`); both disable the native fast path
- Field `markdown: true` renders a safe Markdown subset (`**bold**`, `*italic*`, `` `code` ``) in HTML/PDF: the text is escaped before the fixed tags are applied, and CSV/XLSX keep the plain text
- Multilingual PDF footer labels: pt, en, es, fr, de, it and nl (English fallback), shared by the Chromium footer template and the WeasyPrint footer
- `CsvOptions`, `TextOptions` and `RenderOptions` TypedDicts documenting the CSV, plain-text and HTML option surfaces
- Typed errors at the remaining boundaries: `PdfOptionError` (PDF options), `InputError` (input builders) and `SignatureError` (signing), all still `ValueError` subclasses

### Changed
- `meta.style`: location-based styling for `header`, `title`, `subtitle` and `summary` (`color`, `background`, `bold`, `italic`) in HTML and XLSX, like Great Tables `tab_style`; the native XLSX fast path steps aside when it is set
- HTML accessibility: chart SVGs carry an `aria-label`, spanner header cells use `scope="colgroup"` (empty spacers are `aria-hidden`), the note/secondary text color is darker (#646c79) to meet WCAG AA on striped rows, an axe-core audit of a representative report found no WCAG 2.1 AA violations, and structural/contrast tests enforce it in CI
- The CLI refuses to write the output over the input file (previously possible with an explicit `--format` matching the input extension)
- Mutation-testing smoke now covers the text sanitizer, media validation, signing and the `.toon` parser (advisory and local, not CI)
- Internal: `exporting/xlsx.py` was split into the `exporting/xlsx` package (`options`, `native`, `styles`, `writers`); the public API and the `isis_report_lib.exporting.xlsx` import path are unchanged
- Internal: `layout.py` was split into the `layout` package (`rows`, `fields`, `convert`, `build`); the public API and the `isis_report_lib.layout` import path are unchanged
- PT-BR docs: the comparison, security and support pages are translated and linked from the PT-BR navigation
- Internal: `pdf_metadata.py` was split into the `pdf_processing` package (`common`, `metadata`, `compliance`, `encryption`, `attachments`, `fonts`, `postprocess`); the public API and the `isis_report_lib.pdf_metadata` import path are unchanged
- Internal: `export.py` was split into the `exporting` package (`tables`, `values`, `csv`, `xlsx`) and `Column`/`Table` moved to `models.py`; the public API and the `isis_report_lib.export` import path are unchanged

## [1.2.0] - 2026-12-15
### Added
- In-cell data bars for HTML/PDF: `data_bar: true` fields now get a `background-image` gradient sized by the column domain (computed like `color_domain`) while XLSX keeps the native Excel bars
- Chart kinds `area`, `scatter`, `stacked` (multi-series via `series`) and `gauge` (half-donut with min/max/label) in the inline SVG builder; the native Excel chart now also covers `area`
- `xlsx_options={"excel_table": True}` wraps each data table in an Excel table (ListObject with its own filter, banded rows and structured reference) with unique headers and table names; it disables the native fast path. `XlsxOptions` documents the surface.
- `bench.py --memory-check`: per-phase peak-heap budgets at 100k rows (`bench_budgets.json` `memory`) run in the e2e job, catching XLSX/HTML memory regressions
- Locale matrix tests: golden int/float/percent/currency/date strings for pt-BR, en-US, en-IN, de-DE, fr-FR, ja-JP and ar-SA, plus a cache-isolation test
- Typed errors: `isis_report_lib.errors` with `ReportError` (subclass of `ValueError`) and specific classes (`PayloadError`, `QuotaExceededError`, `FormattingError`, `TemplateError`, ...), applied to payload/quota, locale and template failures
- `PdfOptions` TypedDict documenting every `pdf_options` key for editors and type checkers
- Security inspection: `inspect_pdf_security(pdf, password=...)` returns a `PdfSecurityInfo` (cipher, encryption version/revision, key length, metadata encryption, permission bits) and `isis-report inspect` prints it (text and `--json`)
- Write-only XLSX fallback: the openpyxl writer streams rows through `Workbook(write_only=True)` (charts keep the random-access path); at 1M rows the peak drops from 2552 MiB to 0.9 MiB of Python heap (5.8 GiB → 350 MiB RSS)
- Incremental writers: `write_csv`/`write_xlsx` (and `exporting.write_csv`/`write_workbook`) write to file-like objects instead of returning the full text/bytes; at 1M rows the CSV peak memory drops from 52 MiB to 0.3 MiB
- PDF/A-1a/2a/2u/3a/3u: `pdf_a` now accepts the full PDF/A profile set (`1a/1b/2a/2b/2u/3a/3b/3u/4/4e/4f`); `a` levels add the tagged/Unicode marker on top of the existing structure and `u` levels the Unicode conformance, all validated with veraPDF in CI
- PDF/A-1b: `pdf_a="1b"` writes PDF 1.4, the sRGB output intent and `pdfaid:part=1` XMP, adds CIDSet streams for the Type0 font subsets (used CIDs from page/form content plus the `/W` array) and drops the Info dictionary so it never diverges from XMP; it rejects attachments and PDF/UA-1
- Attachment reading: `list_pdf_attachments(pdf, password=...)` and `extract_pdf_attachment(pdf, name, password=...)` read embedded files from the `EmbeddedFiles` name tree and catalog `/AF` (deduped, 1024-file / 64 MiB limits); the CLI gains `isis-report inspect [--json] [--extract NAME -o OUT] [--password-env VAR]`
- CI conformance check: `scripts/check_pdfa.py` generates reference PDF/A-1a/1b/2a/2b/2u/3a/3b/3u/4/4e/4f and PDF/UA-1/2 files and validates them with veraPDF (`verapdf/cli` Docker image) in the e2e job
- Fuzz target for the PDF post-processing options (`fuzz/fuzz_pdf_metadata.py`): metadata, PDF/A, attachments and encryption must return PDF bytes or `ValueError`, never an internal exception
- PDF/UA-2 markers and structure repairs: `pdf_options={"pdf_ua2": True}` writes `pdfuaid:part=2`/`rev=2024` on PDF 2.0 and repairs Chromium's structure tree (PDF 2.0 namespace, content-item wrapping, `NonStruct` flattening, table-row padding, `/P` entries, figure `/Alt`, structure destinations); it combines with PDF/A-4 and is validated with veraPDF `ua2`
### Changed
- Internal: `pdf_metadata.py` was split into the `pdf_processing` package (`common`, `metadata`, `compliance`, `encryption`, `attachments`, `fonts`, `postprocess`); the public API and the `isis_report_lib.pdf_metadata` import path are unchanged
- Internal: `export.py` was split into the `exporting` package (`tables`, `values`, `csv`, `xlsx`) and `Column`/`Table` moved to `models.py`; the public API and the `isis_report_lib.export` import path are unchanged
- PT-BR docs: the comparison, security and support pages are translated and linked from the PT-BR navigation

## [1.1.0] - 2026-12-10
### Added
- Experimental WeasyPrint PDF backend behind the optional `[weasyprint]` extra: `pdf_options={"backend": "weasyprint"}` or `ISIS_REPORT_PDF_BACKEND`; capability negotiation, `tagged`/`outline` support, data-URI-only egress and an explicit `ValueError` for right-to-left documents
- PDF backend parity snapshot: `scripts/compare_pdf_backends.py` compares WeasyPrint with the committed Chromium gallery (pages/text similarity/size)
- Visual parity report: `scripts/compare_pdf_visuals.py` rasterizes page images and writes side-by-side/diff artifacts; WeasyPrint now renders a CSS page footer (printed-at/page/powered-by with the brand logo) and light divider rules
- PDF metadata and PDF/UA markers: `pdf_options={"pdf_ua": True}` writes Info/XMP, `/Lang`, `/MarkInfo`, `/ViewerPreferences` and `pdfuaid` (Chromium only, header/footer disabled); `metadata` overrides the Info fields and `audit_pdf_fonts` reports whether fonts are embedded
- PDF/A-2b/3b/4 output intents and attachments: `pdf_a="2b"|"3b"|"4"|"4e"|"4f"` adds the sRGB ICC profile and `pdfaid` XMP; `attachments=[{name,data,mime_type}]` embeds files (3b/4e allow, 2b rejects, 4f requires one; 4 base rejects arbitrary embedded files; all PDF/A-4 variants are PDF 2.0 without the Info dictionary)
- AES-256 PDF encryption with user/owner passwords and permission flags via `pdf_options`; fail-closed with PDF/A/PDF/UA, passwords redacted from logs
- Encrypted-PDF reading: `decrypt_pdf(pdf_bytes, password)` returns an unprotected copy and `audit_pdf_fonts(..., password=...)` decrypts in memory; wrong or missing passwords raise a generic `ValueError` that never echoes the password
- Advisory WeasyPrint CI job (Ubuntu Pango/HarfBuzz, Windows MSYS2 Pango, macOS Homebrew) runs the backend integration tests and text parity; visual parity stays local because PyMuPDF is AGPL-3.0; the job is not part of `gate`
- Docs/wiki drift check: `scripts/check_wiki_drift.py` validates a curated fact list and a manual/weekly workflow reports gaps
- Property-based tests (Hypothesis) for formatting, layout totals/order, TOON parsing, HTML escaping and `verify_pdf`; run in the normal CI suite
- Local mutation-testing smoke (`scripts/mutation_smoke.py`, mutmut) for the text sanitizer; advisory, not a CI gate
- RTL layout support: `meta.direction="rtl"` sets `<html dir="rtl">` and logical table/crosstab/image alignment; missing direction defaults to `ltr`, invalid values raise
- `from_polars(df, meta=None, layout=None)` input builder for Polars DataFrames, with the optional `[polars]` extra; NaN/null become `None` and dates/datetimes pass through
- `from_arrow(table, meta=None, layout=None)` input builder for PyArrow Tables/RecordBatches (`[arrow]` extra) and `from_duckdb(source, query=None, meta=None, layout=None)` for DuckDB connections/relations (`[duckdb]` extra); nulls and NaN become `None`
- `from_dbapi(source, query=None, parameters=None, meta=None, layout=None)` input builder for any DB-API connection or cursor (sqlite3, psycopg, oracledb, ...); columns come from `cursor.description`, nulls/NaN become `None`, and only library-owned cursors are closed
- CLI: `generate` and `render` accept `--format text` (or a `.txt` output), using the visible-only, sanitized `render_text` export; no browser is needed
- Benchmarks: `bench/bench.py` prints median/min/max for shaping, HTML rendering and CSV/XLSX export; the `--check` CI budgets are unchanged
### Changed
- The `[weasyprint]` extra requires WeasyPrint 66+ (tagged PDF support); the backend raises `ValueError` for `meta.direction="rtl"` instead of rendering a document it cannot lay out
- Faster `int`/`float`/`percent`/`currency` formatting: parsed Babel locales and patterns are cached; on the 100k-row bench, CSV drops from ~8.4s to ~3.5s and HTML from ~8.7s to ~5.1s
### Fixed
- XLSX column widths are sized per column instead of per cell, avoiding overly wide sheets
- WeasyPrint divider rules use the light border color instead of the default black `hr`
- WeasyPrint footer now matches Chromium: 10px text, top alignment in the bottom margin and the same page-edge padding for the printed-at, page count and brand logo

## [1.0.0] - 2026-12-01
### Added
- Support and deprecation policy (`SUPPORT.md` and `docs/support.md`): last two minors, Python 3.11+, one-minor warning before removal and documented security exceptions
- CLI: `generate` and `render` accept JSON Lines (.jsonl) input, with extension detection and an explicit `--input-format jsonl` option
- PDF debug dump (opt-in): `debug_dir`/`--debug-dir` writes the rendered HTML, a full-page PNG and a Playwright trace; never enabled by the payload and capped at 50 MiB per artifact
### Changed
- **Breaking:** Playwright is now the optional `[pdf]` extra; install `isis-report-lib[pdf]` for PDF generation. HTML, XLSX, CSV and text exports no longer pull a browser.
- Windows/macOS PDF smoke is now a required part of the `gate` check, and the package classifier is `Development Status :: 5 - Production/Stable`

## [0.18.0] - 2026-11-30
### Added
- `from_jsonl(source, meta, layout, encoding)` input builder: reads newline-delimited JSON (JSONL), one object per line, with blank-line skipping and line-numbered `ValueError` for malformed or non-object records
- PDF options: `print_background` (default true), `scale` (0.1–2), `page_ranges`, `width`/`height` and `timeout`; service workers blocked and render logs redacted
- CLI: `isis-report --version` prints the installed package version
- Local Jev review tooling: English reports/questions, path-based auto-packs, calibration harness, release preflight (local and `--remote`) and advisory CI artifacts with compact sticky comments
- Monthly Jev calibration reminder workflow (no API call or secret)
- Reusable isis-report-lib logo assets for the docs site, README and favicon, generated from the report template
### Changed
- The Jev review CI workflow now uses `--auto-packs` for PRs and only comments when there are findings or a `comment`/`block` verdict
- Roadmap split into ADRs for PDF backends, Playwright PDF fidelity and the deferred native core
- PDF CSS backgrounds (data bars/color scales) are printed by default; set `print_background=False` to opt out
- Windows/macOS PDF smoke job (Python 3.14; advisory until the matrix is stable)
- PT-BR documentation site built alongside English, with a language selector and Portuguese landing/quickstart/guide/gallery pages
- Roadmap now links the scoped contributor issues (#93 and #130-#135)
### Fixed
- The docs header revalidates the cached GitHub release tag hourly, so long-lived tabs no longer keep an old project version
- Semgrep CI drops in-source suppressed findings from the SARIF before upload, so reviewed `# nosemgrep` calls no longer remain open in code scanning

## [0.17.0] - 2026-11-27
### Added
- `AI_USAGE.md`, docs security page and `security.txt`; AI-assisted contribution disclosure in CONTRIBUTING and the PR template
- `render_text`/`arender_text` (and `.toon` variants): visible-only, sanitized plain-text export with a `REPORT DATA` boundary for AI/RAG ingestion
### Changed
- Docker runtime lock bumped to 0.16.0; the local image matches the published release
### Security
- Validation errors no longer include payload values; messages name the field/path and expected type, and the schema-validation cause is suppressed so Pydantic never logs input values
- Documented AI-ingestion and prompt-injection guidance; agents now follow explicit untrusted-content and secrets rules

## [0.16.0] - 2026-11-26
### Added
- Runnable `demo/` folder: a board-pack payload that renders PDF/HTML/XLSX/CSV with TOC, watermark, KPI, crosstab and native XLSX charts
- Portuguese (pt-BR) quickstart page in the documentation, linked from the site navigation
- GHCR image (`ghcr.io/thepaneb/isis-report-lib`) built from the release wheel and pushed by `publish.yml`; stable releases also update `latest`
### Changed
- Dockerfile pins the Python base image by digest and installs the runtime from a hash-pinned `docker/requirements.txt`
- Fork PRs with only docs/config changes get trusted empty GuardDog, Semgrep and CodeQL analyses from `fork-sarif.yml`; code- or dependency-changing forks still need a same-repo integration branch

## [0.15.1] - 2026-11-26
### Added
- Composite GitHub Action (`.github/actions/render`) that installs a pinned release and skips Chromium for non-PDF outputs, plus an example workflow (`examples/github-action.md`)
- `Dockerfile` with Chromium and fonts, including a build-time PDF smoke test
- Issue forms, pull request template, Discussions and starter `good first issue`s for contributors
### Fixed
- `examples/sales_order.toon` no longer carries the legacy `meta.type` key, so the committed example passes the strict payload gate

## [0.15.0] - 2026-11-26
### Added
- `image` sections (data-URI PNG/JPEG/WebP/GIF, `alt`/`caption`/`width`/`align`), `meta.logo` and `meta.watermark` (string or `{text, opacity, color, angle, size}`); images are payload-only, capped at 2 MiB decoded, and SVG is rejected
- `toc` sections with internal links to every titled section
- Native Excel charts for `chart` sections (`bar`/`line`/`pie`/`donut`, including horizontal bars)
- PDF outline/bookmarks generated from headings by default (implies a tagged PDF; `pdf_options={"outline": False}` opts out)
### Changed
- XLSX chart sections keep the label/value data table and add a native Excel chart

## [0.14.0] - 2026-11-25
### Added
- Operator-level DoS quotas: `DEFAULT_LIMITS` (1M records / 64 MiB) enforced by default, `limits=` on the API and CLI `--max-rows/--max-bytes/--unlimited`; payload `meta.limits` may only tighten
- `--require-key-permissions` on `sign`/`verify` to fail (instead of warn) on POSIX when a key file is group/other-readable
### Changed
- HMAC keygen/sign require at least 32 bytes; `verify_pdf` still accepts legacy short keys for existing seals and reports a warning
- License policy reviewed: LGPL/MPL remain allowed (weak copyleft compatible with MIT; MPL appears via `certifi`/`pathspec` in the CI toolchain)
- CI: GuardDog scans the project's dependency environment (only `threat-*` findings go to code scanning; full capability SARIF stays an artifact); the previous job scanned its own toolchain

## [0.13.1] - 2026-11-24
### Added
- Project: OpenSSF Best Practices **Passing** badge (self-certified at `bestpractices.dev/projects/17047`); Scorecard `CII-Best-Practices` now 5
- Fuzzing: Atheris targets for the untrusted-input parsers (`.toon`, JSON payload envelope, layout specs) in `fuzz/`, run time-boxed on every PR and deeper weekly (`fuzz.yml`); closes Scorecard `Fuzzing`
- Hash-pinned CI toolchain: every workflow install from `pip install --require-hashes` locks (`.github/requirements/requirements-*.txt`, `docs/requirements-docs.txt`), regenerated by `scripts/lock-requirements.sh` (uv, universal); closes Scorecard `Pinned-Dependencies`
### Changed
- Releases are now draft-first: `publish.yml` runs on the tag push, attaches the wheel, sdist, SBOM and `provenance.intoto.jsonl` to a draft release, uploads to PyPI and publishes the release last; this is required for GitHub immutable releases
### Fixed
- Log encoding: caller-controlled log fields are escaped (CR/LF, ANSI/control characters, Unicode separators) via `logging_utils.log_value`, with `LogEncodingFilter` on the package logger as a safety net; ASVS 7.3.1 now Pass
- Nested group fields holding a scalar (or a bare dict) now fail closed with `ValueError` naming the field, instead of raising `TypeError` from inside traversal (found by fuzzing)
- Top-level records that are not objects fail closed with `ValueError` naming the index (found by fuzzing)
- Composed documents: `table`/`crosstab` sections with a non-list `data` or a non-object `layout` fail closed with `ValueError` instead of `AttributeError`/`TypeError` (found by fuzzing)

## [0.13.0] - 2026-11-23
### Added
- Supply-chain layer: CodeQL advanced setup (Python + Actions, weekly + per-PR), dependency-review PR gate (high+ vulns, GPL/AGPL denied), GuardDog malicious-package scan with SARIF, `pip-licenses` copyleft gate, docs-deps `pip-audit`, Sigstore attestations (SLSA provenance for the release artifacts + SBOM file) on every release
- Strict payload envelope: raw dicts validated against the canonical `ReportPayload` schema (known top-level/meta keys, correct types) fail-closed in `prepare_report`; closes ASVS 13.2.2
- User guide on the docs site (`docs/guide.md`): task-oriented walkthroughs (first report, inputs, sections, signing, hardening, CLI, troubleshooting) with the README kept as exhaustive reference
- Secret scanning: Gitleaks workflow on PR/push/weekly (working tree + history, digest-pinned image, SARIF to code scanning) plus an optional pre-commit hook; closes ASVS 10.2.3

## [0.12.0] - 2026-11-23
### Added
- Documentation site: Zensical + GitHub Pages (`docs.yml`, unified landing + Standards/ASVS/Roadmap/Changelog/Security), strict link-checked build
- DoS quotas: opt-in `meta.limits` (`max_rows` records, `max_bytes` payload bytes) enforced fail-closed in `prepare_report` for every output; CLI `--max-rows`/`--max-bytes`
- Chromium egress deny-by-default: outbound http(s) blocked via per-page route guard, opt-in `allowed_hosts` (API/CLI only, never payload); closes ASVS 12.1.1 (opt-in quotas) and 12.6.1 (deny-by-default + allow-list)
- Signing key rotation: `verify_pdf` accepts `{key_id: key}` mappings (envelope `key_id` selects first) and ordered key lists; `verify` takes repeatable `--key-file`; rotation runbook in `docs/STANDARDS.md` §3.3
- CycloneDX 1.6 `sbom.json` attached to every GitHub Release (stable + prereleases), built reproducibly from the release wheel in an isolated CI env
- SAST: Semgrep workflow on PR/push/weekly (registry packs + custom `.semgrep/` rules locking `STANDARDS.md` §3.2), SARIF to code scanning; drive-by: `publish.yml` tag interpolation now via env (shell-injection), `charts.py` pre-built-SVG exemption documented inline
### Docs
- `docs/ROADMAP.md`: prioritized next items, done log v0.1.0→v0.11.0, and non-goals (single source of truth for what comes next)

## [0.11.0] - 2026-11-19
### Added
- Explicit missing data: field `missing_text` (display text for `None`) and `substitutions` (`{raw: display}` map applied before formatting) in HTML, XLSX and CSV; `empty_text` on flat detail lists, `table` sections and `meta` (whole report) renders a message instead of an empty table (note row/line in XLSX/CSV)
- Dynamic pivot tables: `crosstab` sections (`rows`/`columns` buckets, `measure` + `sum|count|avg|min|max`, row/column/grand totals, `empty_text`) in HTML, XLSX and CSV
- Sparklines: `sparkline` format mask (list of numbers → inline SVG `line`/`bar` nanoplot; `spark_kind`/`spark_color` field options) in HTML/PDF, block-art text (`▁▂▃▄▅▆▇█`) in CSV/XLSX
- Provenance: field `footnote` (`"text"` or `{"mark", "text"}`) with auto marks (`*†‡§‖¶`, then numbers) listed per report/section and exported to the XLSX `Notes` sheet and CSV `# [mark]` lines; `meta.source_note` / section `source` provenance lines
- Expressiveness: `median`/`distinct` aggregates; `color_scale` gradient fills (explicit `cell_rules` win) and `data_bar` native Excel bars; `meta.summary_side` top/bottom grand-summary placement; keep-together print CSS for group headers/rows
- Supply-chain visibility: OpenSSF Scorecard workflow (weekly + on push, SARIF to code scanning) and Codecov coverage reporting via OIDC (no stored token; the 85% bar stays on the pytest gate)
### Docs
- `docs/STANDARDS.md`: architecture, engineering, security and design standards
- `docs/ASVS.md`: OWASP ASVS 4.0.3 applicability mapping, plus `SECURITY.md` disclosure policy
- README badges row with divider (CI, PyPI, docs, ASVS, pip-audit, security)
### Security
- Formal alignment: OWASP ASVS 4.0.3 applicability mapping (`docs/ASVS.md`, L1 target with L2/L3 where met), `SECURITY.md` disclosure policy with private vulnerability reporting enabled, Jinja `SandboxedEnvironment` (SSTI defense in depth), `ruff` S-rules, single-char CSV delimiter validation, world-readable key-file warning
- Stored XSS closed: Jinja autoescaping is now enabled (charts/sparklines emit pre-built `Markup` SVG); remote `<link>` stylesheets are stripped before CSS inlining (no server-side fetches); Chromium renders pages with JavaScript disabled
- Spreadsheet formula injection neutralized: text cells starting with `= + - @` (or tab/CR) are `'`-prefixed in CSV/XLSX (numeric values, including negatives, untouched)
- `verify_pdf` is total again: malformed envelopes/keys report `invalid` instead of raising
- `pip-audit` dependency gate and SHA-pinned GitHub Actions in CI

## [0.10.0] - 2026-11-18
### Added
- Compound rule conditions: several comparison operators in one rule combine with AND (`{"gte": 10, "lt": 20}`); new `between` (`[lo, hi]`, inclusive) and `contains` (substring) operators for `cell_rules`, `$print_when` and `visible_when`; `in`/`not_in` against a non-container is a no-match instead of `TypeError`
- Email-safe inline HTML: `inline_css=True` now resolves CSS variables to literal values (Outlook ignores `var()`), sets `<html lang>` from `meta.locale` and declares `color-scheme: light`
- Perf gate: `bench/bench_budgets.json` smoke budgets + `bench.py --check`, enforced as a CI step in the `e2e` job
### Docs
- CHANGELOG consolidated into per-version sections 0.3.0–0.9.0

## [0.9.0] - 2026-11-13
### Added
- Report signing: `sign_pdf`/`verify_pdf` (HMAC-SHA256 stdlib + Ed25519 via `.[sign]` extra), `keygen`/`sign`/`verify` CLI commands, `SignatureInfo` verdicts
- Batch generation: `generate_many` / `agenerate_many` (semaphore-limited concurrency over the shared pool, ordered rejoin)
- Conditional cell formatting: field `cell_rules` (`{operator, color, background, bold, italic}`, first match wins, optional catch-all) in HTML and XLSX
- Email-ready HTML: `inline_css=True` / `--inline-css` (needs `.[email]` extra)
- `bench/bench.py` timing harness (3000-row baseline: render 0.55s, csv 0.53s, xlsx 1.8s)
- Test coverage 100% (85% gate enforced in CI)

## [0.8.0] - 2026-11-12
### Added
- Data inputs: `from_dataframe` (pandas, optional `.[pandas]` extra), `from_csv`, `from_json`; `.csv` CLI input with `--delimiter`; `isis-report schema` JSON Schema export
### Docs
- Wiki linked from README

## [0.7.0] - 2026-11-11
### Added
- Composed documents: `sections` payloads (`table` with the full tabular engine, `text`, `kpi`, `chart` with dependency-free inline SVG `bar`/`line` charts + `build_chart` API)
- `running_balance` field option: cumulative sums computed in row order (e.g. statement balances); opening balance via `{"of": "<field>", "start": <value>}`
- PDF passthrough: `outline` (clickable outline), `tagged` (accessible PDF), `prefer_css_page_size` via `pdf_options`
- XLSX print polish: repeated header rows, frozen panes, autofilters on every sheet
- CSV `--bom` flag / `bom=True` (UTF-8 BOM for Excel)
- Localized page footer from `meta.locale` (pt → "Impresso em / Página X de Y")
- Charts: `pie`/`donut` kinds and horizontal bars
- `mypy` type-check gate in CI
- XLSX/CSV export aware of sections (each section becomes a sheet/CSV section)
### Changed
- Print timestamp moved to the repeated page footer (right side, next to page count), out of the report body
### Docs
- Landing page linked from README

## [0.6.0] - 2026-11-10
### Added
- Output formats: XLSX (one sheet per detail table, bold totals, `Summary` sheet; needs `.[xlsx]` extra) and CSV (locale-formatted, `# table:`/`# summary` sections), plus `collect_tables`; `isis-report generate --format pdf|xlsx|csv|html`

## [0.5.0] - 2026-11-10
### Added
- Report parameters: `meta.page` (size/orientation/margins), field `aggregate`
  (sum/count/avg/min/max → group footers, detail `tfoot`, grand summary),
  `$print_when` row filters, `$order_by` sorting, `visible`/`visible_when` columns

## [0.4.0] - 2026-11-09
### Added
- Locale-aware formatting via `meta.locale` (Babel/CLDR, default `pt-BR`) + `meta.currency` override; `--locale` CLI flag; `percent`, `currency` and `bool` masks locale-aware
### Changed
- Playwright 1.65, dead code and dead CSS removed
### Fixed
- Recursion guard in the `.toon` parser; security model documented

## [0.4.0rc1] - 2026-11-09
### Added
- `py.typed` marker (typed package)
### Fixed
- PyPI packaging metadata
### Changed
- Dependabot bumps (actions + deps) consolidated in one PR

## [0.3.0] - 2026-11-09
### Added
- Custom templates: `template_dir` + `template_name` across the API and CLI
- `meta.printed_at` auto-filled with the print timestamp; custom PDF header/footer via `pdf_options` and CLI flags
- Extra format masks
- Report theming via `meta.accent_color` (overrides the header brand color)
- TestPyPI auto-publish for pre-releases (`vX.Y.ZrcN`)

## [0.2.0] - 2026-11-09
### Added
- `isis-report` CLI with `generate` (.json/.toon to PDF) and `render` (HTML to stdout/file) subcommands
- Custom templates: `template_dir` + `template_name` across the API and CLI
- Dynamic version from git tags (`hatch-vcs`); automated PyPI publishing on Release
### Changed
- Full English rebase: code, templates (`base`/`tabular`/`tabular_sections.jinja`), tests, examples, docs
### Fixed
- Wheel shipped empty (hatchling `packages` misconfiguration); templates now bundled correctly
- Sync API no longer leaks Chromium processes (browser closed per call)

## [0.1.1] - 2026-11-09
### Changed
- Infra-only release validating the trusted publishing pipeline

## [0.1.0] - 2026-11-09
### Added
- Initial release: dict/`.toon` to PDF, sync + async API, Jinja2 + Playwright, 31 tests, CI matrix

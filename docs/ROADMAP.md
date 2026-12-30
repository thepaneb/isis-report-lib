# Roadmap — isis-report-lib

Single source of truth for *what comes next*, so plans don't live only in
chat memory. Status is updated when a PR merges (move the item to
[Done](#done-v010-to-v0110), never delete it).

Guiding maxim: **faithful presentation of data beats rigid layout.**
Non-goals are listed at the bottom and stay out unless the maxim demands
otherwise.

## Next (prioritized)

**Survey (2026-11-25):** the library is feature-rich and the hardening work is
done; the constraint is adoption, not surface area. The order below reflects
that. Completed in the same pass: output gallery, comparison page, generated
API reference and the docs drift fixes (see [Done](#done-2026-11-25)); the 0.15
visible features landed on 2026-11-26 (see [Done](#done-2026-11-26)).

**Update (2026-11-27):** 0.16.0 shipped with the runnable demo, PT-BR quickstart
and GHCR image, followed by 0.17.0 with the security redaction, AI governance
and safe text export (see [Done](#done-2026-11-27)); distribution is now the
main constraint and is tracked under Adoption below.

**Update (2026-11-30):** 0.18.0 shipped with `from_jsonl`, `--version`, the
PDF fidelity/operability options and the PT-BR docs site; Dependabot/Semgrep
hardening and the Windows/macOS PDF smoke are in place. Planning details for
PDF backends, Playwright enrichment and the native core moved to
[ADRs](adr/index.md).

**Update (2026-12-01):** 1.0.0 is the first stable release: optional `[pdf]`
extra, support/deprecation policy, required Windows/macOS PDF smoke,
`Production/Stable`, CLI JSONL and the opt-in PDF debug dump. The HN/r/Python
posts and the 1.0 LinkedIn posts now cite 1.0.0; the native article remains
scheduled for 2026-12-08/10.

**Update (2026-12-15):** 1.1.0 is released (with `isis-report-core` 0.1.0 for
the native XLSX path) and the Rust port is at 1.1.0. The survey below records
the next evolution points.

**Update (2026-12-17):** 1.4.0 is released with the survey-4 items that landed
(html section, qr_code, Decimal aggregates, literal patterns and rounding,
captions, page breaks, column widths, notebook display, from_markdown and
from_parquet, property tests, automated axe and the free-threaded job).

**Update (2026-12-18):** 1.5.0 is released with the survey-5 items (themes,
mask plugins, `serve`, per-payload batches, `Report` context manager, PDF/A-1
fail-closed, 20-locale matrix, fluent PDF builders, `from_rows`, quota helpers,
the JasperReports guide) plus the PDF/UA-2 corpus repairs.

**Update (2026-12-18):** 1.6.0 is released with native Excel sparklines, the
`Watermark`/`Media` builders, `ReadOptions` and cell tooltips.

**Update (2026-12-21):** 1.7.0 is released with the survey 6-14 work: the MCP
server and validation/inspection CLI (`validate`, `lint`, `structure`, `diff`,
`chart`, `qr`, completions/man), Factur-X/ZUGFeRD hybrid invoices, DOCX output,
new chart kinds/themes, Markdown CLI input, `init --from`, migration guides and
scanner, agent skill/cookbook/`llms.txt` and expanded performance gates.

**Update (2026-12-21):** 1.8.0 is released with the survey 15-16 work and
issue #429: CLI PDF/encryption/reproducible flags and Excel/Parquet/XML inputs,
MCP `export_docx` and custom `render_html` templates, DOCX options/styling and
Office properties, `time`/`datetime` masks with `timezone`, `init --from` for
JSON/JSONL/Markdown/XML and per-page PDF footer content (`meta.footer` /
`layout.$footer`).

**Update (2026-12-22):** 1.9.0 is being released with survey 17 footer parity
(DOCX section footers and XLSX print footers), architecture refactor slices
(validation/options/XLSX modules and native capability adapter), architecture
model docs and migration-guide footer mapping.

### Evolution survey (2026-12-15)

Cross-check of the Rust port (1.1.0), the report-tool ecosystem (WeasyPrint,
ReportLab, fpdf2, Great Tables, pandas Styler, xlsxwriter) and the current
repo state.

**High leverage**
- **PDF/A "a" and "u" profiles** (`1a/2a/2u/3a/3u`) - **done (2026-12-15)**:
  `pdf_a` accepts the full eleven-profile set and every profile passes
  veraPDF in CI, matching the Rust port.
- **Incremental I/O** - **partially done (2026-12-15)**: `write_csv`/
  `write_workbook` stream to file-like objects (`write_csv` peaks at 0.3 MiB
  vs 52 MiB for the full string at 1M rows), the input builders already accept
  readers, and the openpyxl XLSX fallback now uses `write_only` (1M rows:
  2552 MiB → 0.9 MiB of Python heap, 5.8 GiB → 350 MiB RSS; charts keep the
  random-access path). Still open: streaming HTML, which was measured (1049 MiB
  → 1066 MiB of heap at 1M rows): Jinja macros materialize whole sections and
  it only helps the HTML-to-file path (Chromium needs the full document), so
  the template refactor is deprioritized.
- **Richer `inspect`** - **done (2026-12-15)**: reports the cipher,
  encryption version/revision, key length, metadata encryption and permission
  bits (`PdfSecurityInfo`), matching the Rust port.
- **Document the core numbers** - **done (2026-12-15)**: the guide (EN/PT) has a
  "Native XLSX core" section with the `[core]` extra and the 100k/1M results
  (10.13 s → 1.29 s; 118.8 s → 12.3 s; 6.5 GiB → 0.59 GiB RSS).

**Medium**
- **Typed options API** - **done (2026-12-15)**: `PdfOptions`, `XlsxOptions`,
  `CsvOptions`, `TextOptions` and `RenderOptions` document every option dict.
- **Exception hierarchy** - **done (2026-12-15)**: `isis_report_lib.errors`
  with `ValueError`-compatible subclasses, applied to payload/quota,
  formatting, template, PDF-option, input and signing errors.
- **Complete the PT-BR docs** - **partially done (2026-12-15)**: comparison,
  security and support are translated and linked from the PT-BR navigation.
  The generated API reference and the internal docs (ASVS, STANDARDS, ROADMAP,
  contributing) remain English-only.
- **Refresh the comparison page** - **done (2026-12-15)**: it now mentions
  PDF/A + PDF/UA markers, AES-256 encryption and the native `[core]` XLSX
  writer in both English and PT-BR.
- **Locale matrix tests** - **done (2026-12-15)**: a golden matrix (pt-BR,
  en-US, en-IN, de-DE, fr-FR, ja-JP, ar-SA) covers int/float/percent/currency/
  date and asserts alternating locales do not leak cached patterns.

**Exploratory**
- **Richer Excel output** - **done (2026-12-15)**: `xlsx_options` with Excel
  tables and live `SUBTOTAL` total rows, plus per-field data validation
  (`list`/`number`). Merged cells stay out: the write-only path cannot merge.
- **More chart kinds** - **done (2026-12-15)**: `area`, `scatter`, `stacked`
  (multi-series) and `gauge` in the inline SVG builder, plus `area` in the
  native Excel chart.
- **Memory budget in CI** - **done (2026-12-15)**: `bench.py --memory-check`
  enforces per-phase peak-heap budgets at 100k rows in the e2e job (a return
  to random-access XLSX or a 2x HTML regression fails).
- **Great Tables/Styler parity** - **done (2026-12-18)**: in-cell data bars,
  column-relative `cell_rules`, `meta.style`, Markdown cells and cell tooltips
  (`tooltip`/`tooltip_field`) cover the practical Styler/gt surface. Not
  adopted: row-level style rules and image cells (they need a new rule model /
  media validation per cell) - revisit on demand.

### Architecture debt (2026-12-15)

Package-level layering is sound (domain modules do not import the PDF/browser
adapters), but growth left clean-code debts:

- **Split `pdf_metadata.py`** - **done (2026-12-15)**: it is now a stable
  import path over the `pdf_processing` package (`common`, `metadata`,
  `compliance`, `encryption`, `attachments`, `fonts`, `postprocess`).
- **Split `export.py`** - **done (2026-12-15)**: it is a stable import path over
  the `exporting` package (`tables`, `values`, `csv`, `xlsx`).
- **Fix the `crosstab` → `export` inversion** - **done (2026-12-15)**:
  `Column`/`Table` moved to `models.py` so the domain does not import an
  adapter.
- **Reduce private pypdf API use** - **done (2026-12-18)**:
  `writer._objects` is gone (the CIDSet pass now walks the page resources and
  form XObjects through the public API); `writer._add_object` is isolated in
  `pdf_processing.common._add_object` as the single documented dependency; the
  reproducible `/ID` still sets `writer._file_identifiers`, which has no public
  equivalent.
- **Consolidate local imports** - **done (2026-12-18)**: every remaining
  function-level import is a real boundary (an optional dependency such as
  pypdf, openpyxl, Playwright, pyarrow or segno, or a deliberate cycle break
  such as `formatting` → `charts`); the stdlib imports moved to module level.

### Evolution survey 2 (2026-12-15)

Second survey after `1.2.0` and the first survey's items landed; these are the
fronts that are still open or new.

**Internationalization**
- **Footer labels for more locales** - **done (2026-12-15)**: pt, en, es, fr,
  de, it and nl (English fallback), shared by both PDF backends.
- **RTL in WeasyPrint** stays rejected (documented).

**Presentation**
- **Column spanners** - **done (2026-12-15)**: field `spanner` groups consecutive
  columns under one header label (HTML/PDF) and merged header cells in XLSX.
- **Optional interactive HTML** - **done (2026-12-16)**: `render_html(payload,
  interactive=True)` adds a dependency-free sort/filter script to the HTML
  output only (the PDF path stays script-free).
- **More chart kinds** - **done (2026-12-16)**: heatmap, radar and waterfall
  (plus area/scatter/stacked/gauge earlier).
- **Merged cells in XLSX** - **done opt-in (2026-12-18)**:
  `xlsx_options={"merge_title": True}` merges the title/subtitle and forces the
  random-access writer.

**Output formats**
- **Markdown** - **done (2026-12-15)**: `generate_markdown` and the CLI
  `--format markdown`/`.md`.
- **JSON and Parquet** - **done (2026-12-15)**: `generate_json` and
  `write_parquet` (optional pyarrow), with CLI `--format json`/`parquet`.

**Contract and typing**
- Typed options for CSV, text and the service - **done**: `CsvOptions`,
  `TextOptions`, `RenderOptions`, `PdfOptions`, `XlsxOptions` TypedDicts.
- Extend the exception hierarchy to the PDF-option, input and signing
  boundaries - **done**: `PdfOptionError`, `InputError`, `SignatureError`.

**Performance and memory**
- The Babel ceiling - **done (2026-12-16)**: the fast formatter is 2.1-2.3x
  faster and byte-identical across 1082 locales. HTML streaming stays
  deprioritized (the template refactor showed no gain).
- **A 1M-row benchmark job** - **done (2026-12-16)**: the weekly
  `Weekly benchmark` workflow reports timings and peak memory.
- **Split `xlsx.py` and `layout.py`** - **done (2026-12-16)**: both are packages
  now (`exporting/xlsx`, `layout`).

**Accessibility**
- **Audit the generated HTML** - **done (2026-12-15)**: chart SVGs have
  accessible names, spanner headers use `colgroup` scope, a structural test
  checks lang/title/main, alt text, header scopes and heading order, the palette
  contrast is asserted (WCAG AA), and an axe-core run on a representative
  report found no WCAG 2.1 AA violations. The axe run is manual (browser) for
  now; PDF/UA is covered by veraPDF.

**Quality and security**
- **Broaden mutation testing** - **done (2026-12-15)**: `[tool.mutmut]` now
  mutates the text sanitizer, media validation, signing and the `.toon` parser
  with their focused tests (advisory and local, not CI).
- **Threat model** - **done (2026-12-16)**: `docs/threat-model.md` covers
  assets, trust zones, actors, 14 threats with controls and residual risk,
  out-of-scope items and accepted risks.

**Documentation**
- PT-BR - **done (2026-12-17)**: ASVS and contributing are translated;
  `api` (generated), STANDARDS and ROADMAP stay English by decision.

**Distribution**
- Manual: the release posts, Python Weekly and the post registration in
  `paneb-editorial`.

### Evolution survey 3 (2026-12-15)

Third survey after the second survey's items landed. The source has no
TODO/FIXME markers; the largest modules are `xlsx.py` (707), `layout.py` (617),
`formatting.py` (545), `cli.py` (539), `pdf.py` (529) and `compliance.py` (506).

**API and ergonomics**
- **`Report` facade** - **done (2026-12-15)**: `Report(payload)` prepares once
  and exposes `render_html`/`export_*` (PDF through the regular pipeline); the
  Rust port's `Report::builder` equivalent.
- **Excel input** - **done (2026-12-15)**: `from_excel` reads an `.xlsx`
  workbook (path or file object) with sheet selection, header row, duplicate
  name suffixing and an early row limit (openpyxl is already optional).
- **JSON CLI errors** - **done (2026-12-17)**: `isis-report generate --json`
  prints `{output, format}` (and `{error}` on stderr), and `inspect` has its
  own `--json`.

**Presentation**
- **Optional interactive HTML** - **done (2026-12-16)**: `interactive=True`
  (CLI `--interactive`) adds a dependency-free sort/filter script to the HTML
  output only; the PDF path stays script-free.
- **Heatmap/radar/waterfall charts** - **done (2026-12-16)**: all three in the
  inline SVG builder (radar also maps to a native Excel radar chart).
- **Merged cells in XLSX** - **done opt-in (2026-12-18)**: `merge_title`.

**Engineering and quality**
- **Reproducible output** - **done (2026-12-16)**: `xlsx_options=
  {"reproducible": True}` rewrites the zip with fixed timestamps and document
  dates, and `pdf_options={"reproducible": True}` normalizes PDF/XMP
  timestamps and derives a stable trailer `/ID` (use a fixed
  `meta.printed_at`; incompatible with encryption).
- **Remaining splits** - **done (2026-12-16)**: `exporting/xlsx` is a package
  (`options`, `native`, `styles`, `writers`) and `layout` is a package
  (`rows`, `fields`, `convert`, `build`), both behind unchanged import paths.
- **Weekly 1M benchmark** - **done (2026-12-16)**: a `Weekly benchmark`
  workflow runs the 1M-row timing and memory benches on Mondays (and on
  demand), posting the report to the job summary and a 90-day artifact.
- **Threat model** document beyond the ASVS self-assessment.
- **Free-threaded Python (3.13t/3.14t)** - **audited and documented
  (2026-12-16)**: `docs/thread-safety.md` states what is thread-safe (pure
  exports, caches, per-call objects) and that the browser pool must stay on one
  event loop; the native core is not audited for free-threading. A dedicated
  free-threaded CI job remains.
- **Fast numeric formatter** - **done (2026-12-16)**: the `int`/`float`/
  `percent` masks use a Babel-equivalent fast path (Decimal quantization,
  3-digit grouping, cached locale symbols), proven equal across 1082 locales
  and 64,920 comparisons plus a Hypothesis test. Formatting is 2.1-2.3x faster;
  at 100k rows HTML drops from 5.0 s to 3.84 s and CSV from 3.43 s to 1.85 s.

**Documentation and distribution**
- **PT-BR remaining** - **done (2026-12-17)**: ASVS and contributing are
  translated; STANDARDS and ROADMAP stay English as the canonical, frequently
  changing sources, and the API reference is generated in English by design.
- **Publish 1.3.0** - **done**: 1.3.0, 1.4.0 and 1.5.0 are on PyPI; the manual editorial items remain.

**Suggested priority:** `Report` facade, `from_excel`, interactive HTML,
reproducible output, 1.3.0.

### Evolution survey 4 (2026-12-16)

Fourth survey after `1.3.0`: the earlier surveys are essentially done, so this
one mixes new fronts with carried-over leftovers.

**Integration and ergonomics (new)**
- **Notebook display** - **done (2026-12-16)**: `Report._repr_html_` renders inline
  in Jupyter (plus a concise `__repr__`).
- **JSON CLI output** - **done (2026-12-17)**: `generate --json` (see above).
- **Symmetric inputs** - **done (2026-12-17)**: `from_excel`, `from_parquet`
  and `from_markdown` exist alongside the CSV/JSON/TOON/DataFrame/Polars/
  Arrow/DuckDB/DB-API builders.
- **Jinja component library** - **done (2026-12-17)**: the bundled
  `components.jinja` provides `cover`, `kpi_grid`, `signature_block` and
  `disclaimer` macros for custom templates.

**Outputs and presentation**
- **JSONL** - **done (2026-12-17)**: `generate_jsonl` (one object per line) and
  CLI `--format jsonl`/`.jsonl`.
- **Native Excel charts** - **partially done (2026-12-17)**: `stacked` now maps
  to a stacked bar chart; `scatter` with a numeric `x` was added in survey 7.
  `waterfall` has no openpyxl chart class.
- **Merged cells in XLSX** - **done opt-in (2026-12-18)**: `merge_title`.
- **Native Excel sparklines** - **done (2026-12-18)** without xlsxwriter:
  `xlsx_options={"native_sparklines": True}` writes the numbers to hidden
  helper columns and injects the x14 sparkline extension into the sheet XML.

**PDF and conformance**
- **Typed AFRelationship for attachments** - **done (2026-12-17)**:
  `relationship` on each attachment (Data/Source/Alternative/Supplement/
  EncryptedPayload/FormData/Schema), written as `/AFRelationship`.
- **Harden PDF/UA-2 against a corpus** - **done (2026-12-17)**:
  `scripts/check_ua2_corpus.py` validates six complex documents (demo, wide
  table, nested groups, sections with image/chart/HTML, RTL, empty) with
  veraPDF in CI. It drove three repairs: `<LI>`→`<Link>` wrapping in an
  `LBody`, span-aware table-row padding and `/Artifact` marking of untagged
  decorative content (never untagged text).

**Performance**
- **Extend the native core** to more features to
  shrink the fallback surface - **in progress (2026-12-17)**:
  `isis-report-core` 0.2.0 writes cell rules and color scales through a style
  palette, 0.3.0 writes date/datetime cells and native data bars, and 0.4.0
  adds explicit column widths and column spanners. Charts, validations, Excel
  tables, total formulas and `meta.style` still fall back.
- **HTML peak memory** at 1M rows - **investigated (2026-12-18)**:
  post-hoc minification removes 58% of the output (indentation between block
  tags) but *raises* the peak (tokenizing millions of cells costs more than the
  smaller final string saves: 269 MiB vs 105 MiB at 100k), and the 1M run under
  tracemalloc effectively hung. The remaining path is template-level
  whitespace control (Jinja trim markers or reindented templates), which
  touches every template; streaming was already deprioritized.

**Quality and security**
- **Free-threaded CI job** - **done (2026-12-17)**: an advisory
  `free-threaded (3.14t)` job runs the pure export tests on a GIL-free build
  with a per-test timeout (the browser pool and native core stay unsupported
  there).
- **Automated axe/pa11y** - **done (2026-12-17)**: `scripts/check_a11y.py` runs
  axe-core (downloaded from a pinned CDN URL, SHA-256 verified) in headless
  Chromium over the demo report and fails on violations (in the e2e job).
- **Property tests for `exporting`/`pdf_processing`** - **done (2026-12-17)**:
  Hypothesis invariants for CSV shape, Markdown escaping, PDF date
  normalization idempotency, CIDSet membership and the totality of the option
  normalizers.

**Documentation and distribution**
- **PT-BR remaining** - **done (2026-12-17)**: ASVS and contributing are
  translated; STANDARDS and ROADMAP stay English as the canonical, frequently
  changing sources, and the API reference is generated in English by design.
- **Pending release posts** (1.2.0 to 1.5.0) and **Python Weekly**.

**Suggested priority:** notebook display, JSON CLI + `from_parquet`, a wider
native core, the free-threaded job, automated axe.

### Evolution survey 5 (2026-12-17)

Fifth survey, focused on parity with the Rust port (now at `1.3.0`) and new
fronts.

**Parity with the Rust port**
- **Public low-level helpers** - **partially done (2026-12-17)**:
  `normalize_limits` and `check_quotas` are public; `validate_payload_shape`
  is covered by `payload_schema()` plus `prepare_report`, and there are no
  `Limits`/`Payload`/`Meta` wrapper types.
- **Fluent option builders** - **done (2026-12-17)**: `PdfProfile`,
  `PdfPermissions`, `PdfEncryption` and `PdfMetadata` chain into the plain
  `pdf_options` dict (`to_dict()`), alongside the TypedDicts.
- **`from_rows(rows, columns)`** - **done (2026-12-17)**: sequences with column
  names or dicts, short rows filled with `None`, wider rows rejected.
- **`ReadOptions`, `Media`/`Watermark` types** - **done (2026-12-18)**:
  `ReadOptions` TypedDict plus `Watermark`/`Media` builders (`to_dict()`), while
  the builders still accept plain dicts.
- **`generate_many_with`** - **done (2026-12-18)**: `(payload, pdf_options)`
  pairs in a batch (`agenerate_many_with` too).
- **PDF/A-1 fail-closed with an actionable error** - **done (2026-12-18)**:
  transparency (alpha < 1, blend modes, soft masks, transparency groups),
  soft-masked images and JPEG 2000 are rejected pointing to PDF/A-2b/3b.
- **20-locale formatting matrix** - **done (2026-12-17)**: the golden matrix
  now covers 20 locales for int/float/percent/currency/date.

**New fronts**
- **i18n of built-in strings** - **done (2026-12-17)**: the `bool` mask and the
  Summary/Notes headers follow the locale (pt, en, es, fr, de, it, nl). Sheet
  names, CSV markers and CLI messages stay English as stable identifiers.
- **`isis-report serve`** - **done (2026-12-18)**: a localhost preview server
  that re-renders the HTML on every request (`--host`, `--port`, `--open`).
- **Plugin registry** - **masks done (2026-12-18)**: `register_mask`/
  `available_masks` plus `isis_report_lib.masks` entry points; third-party
  *sections* are not pluggable yet (they would need a Markup contract).
- **JasperReports migration guide** - **done (2026-12-17)**:
  `docs/jasper-migration.md` (and the PT-BR mirror) maps JRXML concepts to
  payloads, with a worked example and the gaps.
- **`Report` as a context manager** - **done (2026-12-18)**: `with Report(payload)
  as report:` and `close()` (later exports raise). Option chaining is covered by
  the fluent PDF builders.
- **Template themes** - **done (2026-12-18)**: `meta.theme` with built-in
  brand kits (`default`, `mono`, `forest`, `sunset`) or custom tokens
  (`brand_color`, `strips`, `header_contrast`, `font`), applied to HTML/PDF and
  the XLSX header (the logo stays in `meta.logo`).
- **Opt-in merged cells** - **done (2026-12-18)**: `xlsx_options={"merge_title":
  True}` merges the title/subtitle (it forces the random-access writer).
- **Regenerate the public gallery** - **done (2026-12-18)**: regenerated from
  `examples/board_pack.py`.

### Evolution survey 6 (2026-12-18)

Sixth survey after `1.6.0`, focused on Rust parity, documentation tooling and
migration packages.

**Rust parity**
- Surface parity is closed (builders, `from_rows`, `ReadOptions`/`Media`/
  `Watermark`, quota helpers, `validate_payload`, PDF/A-1 fail-closed, 20
  locales). The Rust port now keeps a parity matrix against the Python test
  suite, so the remaining differences are representational: the
  `Limits`/`Payload`/`Meta` wrapper types are replaced by `DEFAULT_LIMITS`,
  validated dicts and the pydantic `MetaInfo`/`ReportPayload`.

**Documentation tooling**
- Adopt **Diátaxis** for the docs structure (tutorial / how-to / reference /
  explanation).
- Add **Vale** (prose lint, Google or Microsoft style as a base),
  **markdownlint** and **lychee** (link checking) to CI.
- Optional: `typos`/`cspell` with a bilingual dictionary.
- No site change: Zensical stays (mdBook, Docusaurus, Quarto, Antora and Read
  the Docs were considered and not needed).

**Skills, playbooks and toolboxes for migration**
1. An embedded **agent skill** (`SKILL.md`): how to generate reports, the safe
   payload contract and the pitfalls, distributed in the wheel, the docs and
   the repo.
2. A **migration playbook**: the JasperReports guide plus a step-by-step
   checklist (inventory, map bands, validate with veraPDF, decommission).
3. An executable **toolbox**: `init`, `schema`, `serve`, `inspect` and the
   GitHub Action in one indexed page (JSON + docs) with ready examples.
4. A **check**: a project validator (payload/template against the schema) on
   top of `release_preflight.py --self-test`.
5. **Distribution**: wheel package data, GitHub Release, docs site and GHCR.

### Evolution survey 7 (2026-12-19)

Seventh survey after `1.6.0` and the sixth survey's work landed, focused on new
output formats and extension points.

**Outputs and formats**
- **DOCX output** - **done (2026-12-19)**: `generate_docx` writes a Word
  document (headings, tables, summary) through the optional `[docx]` extra
  (python-docx); the CLI accepts `--format docx`.
- **Images in cells** - **done (2026-12-19)**: field `image: true` renders a
  data-URI image in HTML/PDF after the media gate validates it (CSV/XLSX keep
  the column label).
- **Examples in the JSON Schema** - **done (2026-12-20)**: `payload_schema()`
  includes two complete payload examples (tabular and composed) plus
  property-level examples for `meta`, `layout`, `data`, `sections` and every
  `MetaInfo` field, so editors complete payloads and `isis-report schema`
  ships them.

**CLI and automation**
- **Batch CLI over a directory** - **done (2026-12-19)**:
  `isis-report generate reports/ -o out/` renders every payload file, with per-file
  errors and a guard against overwriting an input.
- **`--quiet`/`--verbose` and structured progress** - **done (2026-12-20)**:
  `-q/--quiet` and `-v/--verbose` on `generate`, `render` and `validate`
  (verbose progress and timing on stderr); batch `generate --json` streams one
  JSON event per file (`status`, `input`, `output`, `format`, `size`,
  `duration_ms` or `error`).

**Extensibility**
- **Section plugins** - **done (2026-12-19)**: `register_section`/
  `available_sections` plus `isis_report_lib.sections` entry points; the
  renderer returns HTML that is always allow-list sanitized and flattened to
  text in the table exports.
- **Custom fonts** - **done (2026-12-20)**: the base template exposes
  `{% block head %}` after its stylesheet; the custom-templates guide and
  cookbook (EN/PT-BR) show generating a template with a WOFF2 data-URI
  `@font-face` and overriding `--custom-font` (Chromium embeds/subsets it in
  the PDF).

**Documentation**
- **Diátaxis restructure** - **done (2026-12-19)**: the guide was split into
  `tutorials/`, one-page `how-to/` guides and `explanation/` pages (reference
  pages stay at their URLs), `guide.md` remains the how-to hub, and the EN/PT-BR
  navigation is grouped into the four modes with landing pages.
- **Cookbook** - **done (2026-12-20)**: `docs/how-to/cookbook.md` (EN/PT-BR)
  with twelve executable recipes (nested groups, Decimal totals, running
  balance, filters/sorting/page breaks, highlights, widths/spanners/missing
  values, footnotes/Markdown cells, themes, composed pack, crosstab, Excel
  extras, reproducible PDF/A and batch CLI), linked from the how-to hub.

**Quality**
- **Native Excel scatter with a numeric x column** - **done (2026-12-20)**:
  `chart.kind = "scatter"` accepts `x` (numeric, paired with `values`); SVG
  spaces points proportionally, tables get `X`/`Value`, and XLSX writes a
  native `ScatterChart` (labels-only scatter remains categorical/SVG-only).
- **HTML streaming** (needs the template refactor; the earlier measurement
  showed no gain).
- **Theme gallery** - **done (2026-12-20)**: `docs/gallery.md` shows the same
  sample report (`THEME_PREVIEW`) with `default`, `mono`, `forest` and `sunset`
  plus a token table; `scripts/gen_gallery.py` regenerates the PNGs.

**Suggested priority:** DOCX output, images in cells, batch CLI, Diátaxis,
section plugins.

### Evolution survey 8 (2026-12-20)

Eighth survey after the seventh survey's work landed and the Rust port reached
`2.0.0`, focused on agent surfaces, parity with the newer Rust additions and
the remaining Python-only gaps. The Rust 2.0 release also curated its surface
and added structured error details, an MCP server, `diff`/`chart`/`structure`
commands, template lint, shell completions/man pages, treemap/funnel/bullet
charts and optional PAdES; the ideas below keep the Python contract, Babel and
export fidelity intact.

**Agent and automation surfaces**
- **MCP server** - **done (2026-12-20)**: `isis-report mcp` / `isis-report-mcp`
  runs a stdlib-only newline-delimited JSON-RPC server over stdio with
  `initialize`, `ping`, `tools/list` and `tools/call`; the tools are
  `render_html`, `render_text`, `generate_csv`, `generate_markdown`,
  `generate_json`, `generate_jsonl`, `render_chart` and `payload_schema`,
  with the library's validation, quotas and sanitization, no network, no PDF
  backend and `isError: true` tool errors.
- **`chart` command and public `render_chart(spec)`** - **done (2026-12-20)**:
  `render_chart(spec)` is exported from `isis_report_lib` and
  `isis-report chart <spec.json>|- [-o chart.svg]` renders any chart kind from
  a file or stdin (same escaping/validation); the MCP `render_chart` tool uses
  it.
- **`diff` command** - **done (2026-12-20)**: `isis-report diff <left> <right>
  [--format html|csv|text|markdown|json|jsonl] [--context N]` prints a unified
  diff of the rendered outputs (exit 0 identical with `identical`, 1
  different, 2 input errors) and honors `--locale`, `--delimiter`,
  `--input-format` and the quota flags.
- **Template lint** - **done (2026-12-20)**: `lint_template` returns
  `TemplateLint(variables, unknown_variables)` after following
  extends/include/import dependencies, treating imports/set/macros and the
  rendering context/globals as known; CLI `isis-report lint <template>
  [--input payload] [--template-dir DIR] [--json]` reports variables and
  unknown names with exit 0/1/2.

**Contract and errors**
- **Field-aware error details** - **done (2026-12-20)**: `ReportError`
  subclasses accept a keyword `field` exposed as `error.field` (default
  `None`). Payload envelope, limits/theme, layout field options,
  visibility/running balance/page break, data record/group shape,
  locale/rounding/substitutions, quota and XLSX option errors carry paths such
  as `meta.locale`, `meta.limits.max_rows`, `layout.orders.total.aggregate` or
  `xlsx_options.excel_table`; message text and `ValueError` compatibility are
  unchanged.
- **Public API surface snapshot** - **done (2026-12-20)**:
  `scripts/public_api.py` generates and checks `docs/public-api.txt` with
  every `__all__` name, normalized signatures (annotations stripped for
  interpreter stability), class methods/properties, dataclass/Pydantic fields
  and TypedDict keys (required/optional); `--check` runs in the CI `tooling`
  job and release preflight.

**Charts and outputs**
- **Treemap, funnel and bullet charts** - **done (2026-12-20)**: new
  `kind: "treemap" | "funnel" | "bullet"` SVG builders with accessible names,
  escaped labels, non-negative validation (positive funnel total, equal-length
  bullet `targets`), CSV/XLSX flattening (plus `Target` for bullet) and no
  native Excel chart; available through sections, `render_chart`, the `chart`
  CLI and MCP.
- **PDF structure tree inspection** - **done (2026-12-20)**:
  `inspect_pdf_structure` returns the tagged structure tree (`object`, `role`,
  `title`/`alt`/`actual_text`, `children`, MCID leaves; `[]` when untagged),
  `structure_text` renders it indented, and `isis-report structure <pdf>
  [--json] [--password-env VAR]` exposes it with cycle/depth guards and
  encrypted-PDF support.
- **DOCX composed sections and images** - **done (2026-12-20)**:
  `generate_docx` renders composed `sections` in order (text, table + summary,
  KPI with localized headers, crosstab, chart data tables incl. bullet targets,
  TOC bullets, sanitized HTML text, section sources/footnotes) and embeds
  `meta.logo`/`image` data URIs as pictures with captions and alt text
  (PNG/JPEG/GIF through the media gate); tabular flow is unchanged.

**Deliberately not proposed**
- HTML streaming stays deferred (the earlier measurement showed no gain and a
  higher peak memory); PAdES remains a non-goal (the HMAC/Ed25519 seal is the
  documented contract); native Excel charts stay limited to the kinds
  openpyxl supports (`waterfall`/treemap/funnel/bullet remain SVG).

**Suggested priority:** MCP server, `chart`/`render_chart`, `diff`,
treemap/funnel/bullet charts, field-aware errors.

### Evolution survey 9 (2026-12-20)

Ninth survey after the survey 8 work landed and the Rust port pushed a few
post-2.0 follow-ups, focused on closing the last parity gaps, API consistency
and the developer experience around the expanded surface.

**Rust parity leftovers**
- **Box plot charts** - **done (2026-12-20)**: `kind: "boxplot"`/`"box"`
  renders medians, Q1/Q3 boxes, 1.5 IQR whiskers and outliers for a flat series
  or groups (`labels`, `color`, `outlier_color`, accessible names/titles);
  CSV/XLSX flatten one row per box (Label/Low/Q1/Median/Q3/High/Outliers) and
  no native Excel chart is added; available via sections, `render_chart`,
  `chart` CLI and MCP.
- **CLI completions and man page** - **done (2026-12-20)**: `isis-report
  completions bash|zsh|fish|powershell|elvish [-o FILE]` generates completion
  scripts from the argparse tree (commands, options and choice values) and
  `isis-report man [--format roff|text] [-o FILE]` prints a roff or plain-text
  manual page for every command and option, with no extra dependency.

**API consistency and diagnostics**
- **Complete the `Report` facade** - **done (2026-12-20)**: `Report` now has
  `export_jsonl()`, `export_docx()` (including composed `sections` and images
  like `generate_docx`) and `export_parquet(table=None)` (bytes for the selected
  table, needs `[arrow]`), all reusing the cached preparation and constructor
  limits; the full method list is documented in the README and text-exports
  guides.
- **Finish field-aware errors** - **done (2026-12-20)**: media, charts,
  sections/crosstab, PDF options/backends/post-processing, signing and input
  adapters now raise typed `ReportError` subclasses with dotted `field` paths
  (`sections.0.chart.values`, `pdf_options.metadata.title`,
  `encryption.permissions.copy`, `key`, `rows.1`, ...); CLI `--json` error
  objects and batch error events include `field` when known, and MCP tool
  errors expose `{"error", "field"}` in `structuredContent` while keeping the
  plain text in `content[0].text`.

**Localization**
- **20-locale built-in labels** - **done (2026-12-20)**: `localized_label` now
  covers all 20 locales in the formatting matrix (`pt`, `en`, `es`, `fr`, `de`,
  `it`, `nl`, `ja`, `ar`, `pl`, `tr`, `ko`, `zh`, `sv`, `uk`, `th`, `fa` with
  regional fallbacks and English fallback) for `yes`/`no`, `summary`, `item`/`value`, `table`, `ref`, `note`
  and the chart `target` header; Summary/Notes/KPI headers and the chart
  `Target` column in CSV/XLSX/DOCX follow `meta.locale`.

**Performance, agents and docs**
- **Lean package import and startup budget** - **done (2026-12-20)**: the
  package root resolves public exports lazily through PEP 562 `__getattr__`
  (with `TYPE_CHECKING` imports for static analysis), so `import isis_report_lib`
  no longer pulls API, Babel, pydantic or Jinja modules while
  `from isis_report_lib import X` and `dir()` keep working; cold import dropped
  from ~335 ms to ~60 ms locally and `bench/bench.py --import-check` enforces
  the 150 ms budget in `bench_budgets.json` (CI perf budgets).
- **MCP tools for the new inspection commands** - **done (2026-12-20)**: the
  stdio server exposes `lint_template`, `inspect_pdf_structure` (in-memory
  base64 PDF bytes, optional password, JSON/text output) and `diff` (payload
  JSON strings, format/context -> unified diff or `identical`), with the same
  `structuredContent.field` error contract as the existing tools.
- **Update agent docs** - **done (2026-12-20)**: generated `docs/llms.txt`
  (`scripts/gen_llms.py --check` in CI tooling) indexes the English and PT-BR
  navigation links plus every toolbox command for LLM crawlers; the EN/PT-BR
  cookbook adds recipes for MCP client configuration/tools, `chart` CLI, CI
  `diff`, PDF `structure` inspection and template `lint`.

**Deliberately not proposed**
- PAdES remains a non-goal; HTML streaming stays deferred after its measured
  no-gain result; native Excel charts stay limited to openpyxl-supported kinds
  (box plot joins waterfall/treemap/funnel/bullet as SVG-only).

**Suggested priority:** box plot charts, `Report` facade exports, remaining
field-aware errors, 20-locale labels, lean import/startup.

### Evolution survey 10 (2026-12-20)

Tenth survey after survey 9 closed the Python surface gaps and the Rust port
added post-2.0 MCP, CLI and binary-export features. The Python library keeps its
Babel/CLDR, Chromium and standard-library contracts intact.

**MCP protocol and binary exports**
- **MCP resources and prompts** - **done (2026-12-20)**: initialize advertises
  `tools`, `resources` and `prompts`; `resources/list`/`resources/read` expose
  `isis-report://skill` (`agent_skill()`) and `isis-report://payload-schema`,
  and `prompts/list`/`prompts/get` expose `render_report` (optional `format`,
  default `html`) with a guided user message; unknown resources/prompts return
  `-32602`, keeping stdlib-only stdio JSON-RPC, field-aware tool errors and no
  network/PDF backend.
- **MCP binary export tools** - **done (2026-12-20)**: `export_xlsx` and
  `write_parquet` return JSON `{mime_type, size, base64}` (mirrored in
  `structuredContent`) for an in-memory `.xlsx` workbook and one selected
  Parquet table, reusing `generate_xlsx`/`write_parquet` validation, quotas and
  optional `[xlsx]`/`[arrow]` extras, with `isError: true` for missing extras or
  unknown tables.

**CLI and Python API parity**
- **XLSX option flags in the CLI** - **done (2026-12-20)**: `generate` accepts
  `--excel-table`, `--totals-formula`, `--merge-title` and
  `--native-sparklines`, wired to `xlsx_options` for single and batch
  `--format xlsx` (exit 2 with a clear error for other formats); the parser-driven
  shell completions and man page include them and the CLI recipes document them.
- **`generate_parquet` public helper** - **done (2026-12-20)**:
  `generate_parquet(payload, table=None, limits=None) -> bytes` and async
  `agenerate_parquet` return one collected table as Parquet bytes (needs
  `[arrow]`, table selected by key or first by default); `write_parquet`
  delegates to it, the package root/public API snapshot/docs export it, and the
  MCP `write_parquet` tool reuses it.

**Deliberately not proposed**
- PAdES remains a non-goal; HTML streaming stays deferred after its measured
  no-gain result; native Excel charts stay limited to openpyxl-supported kinds;
  Rust-specific WASM and PyO3 bindings and the differential parity harness stay
  outside the Python package.

**Suggested priority:** MCP resources and prompts, MCP binary export tools,
CLI XLSX option flags, `generate_parquet`.

### Evolution survey 11 (2026-12-20)

Eleventh survey after survey 10 completed the MCP, CLI and Parquet parity work
and the Rust port added histogram charts, native chart polish and payload
validation surfaces. The ideas below keep the Python contracts unchanged.

**Charts**
- **Histogram charts** - **done (2026-12-20)**: `kind: "histogram"` bins a flat
  numeric `values` series with auto `ceil(sqrt(n))` or explicit positive
  `bins`, drawing frequency bars with bin-bound/count tooltips, axis bounds and
  accessible names; routed through sections, `render_chart`, the `chart` CLI
  and MCP, flattening one `Bin`/`Count` row per bin in CSV/XLSX/DOCX while
  staying SVG-only (no native Excel chart).
- **Native XLSX chart axis titles and colors** - **done (2026-12-21)**:
  chart spec `x_title`/`y_title` (validated as strings, field-aware) set axis
  titles on native `bar`/`line`/`area`/`stacked`/`radar`/numeric-x `scatter`
  charts; `color` applies consistently as line stroke for
  `line`/`scatter`/`radar` and solid fill for `bar`/`area`/`stacked`;
  `gauge`/`heatmap`/`waterfall` join treemap/funnel/bullet/boxplot/histogram
  and labels-only scatter as SVG-only, documented in EN/PT-BR.

**Validation for agents**
- **`validate_payload_summary` and MCP `validate_payload`** - **done
  (2026-12-21)**: public `validate_payload_summary(payload, limits=None)`
  returns `{valid, title, locale, tables: [{key, rows, columns}], summary,
  sections}` using the same preparation, quotas and field-aware errors (no
  rendering, network or browser); the new MCP `validate_payload` tool returns
  that JSON summary and `isis-report validate --json` keeps `checked`/`problems`
  while adding per-payload `summaries` (`[{path, summary}]`).
- **MCP diff tool aliases and docs** - **done (2026-12-21)**: `diff_payloads`
  is exposed alongside `diff` with the same schema and shared implementation;
  the agent skill, EN/PT-BR MCP guide, cookbook, toolbox and generated
  `llms.txt` cross-link `validate_payload`, `lint_template`,
  `inspect_pdf_structure` and `diff`/`diff_payloads`.

**Deliberately not proposed**
- PAdES remains a non-goal; HTML streaming stays deferred after its measured
  no-gain result; native Excel charts stay limited to openpyxl-supported kinds;
  Rust-specific WASM/PyO3 bindings and the differential parity harness stay
  outside the Python package.

**Suggested priority:** histogram charts, MCP `validate_payload`, native XLSX
chart axis titles/colors, MCP diff alias and agent docs.

### Evolution survey 12 (2026-12-21)

Twelfth survey after survey 11 landed histogram charts, the payload validation
summary and native chart axis titles/colors. The Rust port then added XLSX chart
sizing/style/legend controls and three themes with partial merging; the Python
docs still have one migration guide (JasperReports) and no migration scanner or
comparison helper for legacy PDFs. The remaining survey 11 item (MCP
`diff_payloads` alias and inspection-tool docs) landed with this survey. The
ideas below keep the Python contracts unchanged.

**Rust parity**
- **Native XLSX chart size, style and legend** - **done (2026-12-21)**:
  chart spec `width`/`height` (positive pixel integers, converted to
  centimetres at 96 px/in for openpyxl, defaults 600x300), `style` (integer
  1-48, default 10) and `legend: false` (hides the legend) are validated with
  field-aware errors, carried into `Table.chart` and applied to every native
  openpyxl chart kind; SVG sizing is unchanged and the EN/PT-BR
  composed-documents guides document the mapping.
- **Theme parity: ocean, slate and midnight with partial merging** - **done
  (2026-12-21)**: `THEMES` gains `ocean` (`#0b5c8a`), `slate` (`#3f4a5c`) and
  `midnight` (`#1f2a44`) with the Rust strip/contrast tokens; token objects
  now merge over the `default` tokens so partial `meta.theme` objects keep the
  unspecified defaults (fixing empty CSS variables); `payload_schema`
  examples, `THEMES` in the public snapshot/docs, tests, gallery PNGs, README
  and EN/PT-BR guides are updated.
- **MCP `diff_payloads` alias and inspection docs** - **done (2026-12-21)**:
  `diff_payloads` is an alias of `diff` in `TOOLS` and the handler (same
  schema, one shared implementation), and `lint_template`,
  `inspect_pdf_structure`, `validate_payload` and `diff` are cross-linked in
  `SKILL.md`, the MCP guide, cookbook and toolbox/llms output.

**Migration guides**
- **Python report-library migration guide** - **done (2026-12-21)**: EN/PT-BR
  `python-migration.md` guides map ReportLab, WeasyPrint and fpdf2 concepts
  (flowables/canvas/HTML, tables, formats/locales, aggregates, styles, page
  headers/footers, images, fonts, charts, TOC, PDF/A-UA, automation) to
  payloads, with before/after examples, what does not map and a verification
  checklist; linked from `comparison.md`, the guide hub, toolbox, nav and
  generated `llms.txt`.
- **Styler and Great Tables migration recipes** - **done (2026-12-21)**: the
  EN/PT-BR cookbook adds before/after `pandas` Styler and Great Tables snippets,
  a mapping table to payload options (`format_mask`/rounding/decimal,
  `cell_rules`/`$row_rules`, `data_bar`, `color_scale`,
  `tooltip`/`tooltip_field`, footnotes, `hide_if_missing`, `markdown`,
  spans/widths, aggregates and crosstabs) and lists CSS/HTML chains with no
  direct equivalent.
- **Migration hub and comparison refresh** - **done (2026-12-21)**: new
  EN/PT-BR `migration.md` hub links JasperReports, Python libraries,
  Styler/Great Tables and the Rust Python-migration guide with a shared
  workflow; `comparison.md` lists current outputs/formats, inputs, 16 SVG chart
  kinds plus native Excel charts, CLI/MCP/Action/Docker automation, signing
  seal semantics and PDF/A + PDF/UA marker caveats; linked from the how-to hub,
  toolbox, nav and generated `llms.txt`.

**Migration tools**
- **JRXML migration scanner** - **done (2026-12-21)**: `isis-report migrate
  jrxml <input.jrxml> [--json] [-o payload.json]` safely parses JRXML
  (rejecting DOCTYPE/entity declarations before parsing, no Java expression
  evaluation), emits a starter payload from
  `<field>`/`<group>`/`<variable>`/text-field `pattern` hints (aggregates,
  decimals, nested group skeleton) and returns an inventory of constructs
  needing manual work (scriptlets, subreports, charts, crosstabs, barcodes,
  images, parameters, queries, complex expressions, absolute layout); covered
  by fixtures, hostile XML and field-aware `InputError` tests, and documented
  in the Jasper migration guide and toolbox.
- **PDF migration comparison helper** - **done (2026-12-21)**:
  `scripts/compare_migration_pdfs.py old.pdf new.pdf [--out DIR] [--report FILE] [--zoom N]`
  compares any legacy tool's PDF with the new isis-report PDF using page counts
  and text similarity (pypdf), adds per-page pixel similarity and saves
  side-by-side/diff PNGs when PyMuPDF + Pillow are installed (tooling-only
  extras), and writes a Markdown acceptance report; documented in the migration
  guides and kept out of the CI gate (linted as tooling only).

**Deliberately not proposed**
- No automatic translation of arbitrary Python drawing code, Java
  expressions/scriptlets or JRXML subreports; the scanner emits a starter
  payload plus an inventory, not a custom renderer.
- No runtime dependency on ReportLab, WeasyPrint or fpdf2 for migration checks;
  the PDF comparison helper uses optional tooling extras only.
- PAdES remains a non-goal; HTML streaming stays deferred; native Excel charts
  stay limited to openpyxl-supported kinds; Rust-specific WASM/PyO3 bindings and
  the differential parity harness stay outside the Python package.

**Suggested priority:** survey 12 items are complete; cut the 1.7.0 release.

### Evolution survey 13 (2026-12-21)

Thirteenth survey after survey 12 completed the migration guides and tools.
The Rust port has since landed consolidated project validation (payload plus
template and effective limits in one report), refreshed its migration
toolbox and documented the 2.0 Factur-X/ZUGFeRD hybrid invoices; Python
already matches its themes, XLSX header branding, bundled `components.jinja`
and HTML accessibility checks. The gaps below keep the Python contracts
unchanged.

**Rust parity**
- **Consolidated project validation** - **done (2026-12-21)**: public
  `validate_project_summary(payload, template_name="tabular.jinja",
  template_dir=None, limits=None)` returns one report (`valid`, payload
  summary, effective `limits`, `template` variables/unknown variables and
  `errors` with `kind`/optional `field`/`message`), auto-selects
  `sections.jinja` for composed payloads and still reports template findings
  from raw metadata for broken payloads; MCP `validate_payload` accepts optional
  `template_name`/`template_dir`/`max_rows`/`max_bytes`; CLI `validate` accepts
  `--template-dir`, `--template-name`, `--max-rows`, `--max-bytes` and
  `--unlimited` while preserving `checked`/`problems`/`summaries`; public API
  snapshot, docs, MCP/agent guides and tests are updated.
- **Markdown input in the CLI** - **done (2026-12-21)**: `.md`/`.markdown`
  and `--input-format markdown` (first GFM table via `from_markdown`) work in
  `generate`, `render`, `serve`, `diff` and `validate`, including batch
  directory discovery; directory `validate` discovers Markdown files with
  tables, accepts `--input-format`/`--delimiter`, and skips documentation
  Markdown files without tables; README, loading-data, CLI recipes, toolbox
  and CLI tests are updated.
- **Factur-X/ZUGFeRD hybrid invoices** - **done (2026-12-21)**: public
  `FacturX(xml, level="en16931", file_name="factur-x.xml", version="1.0")`
  builder with fluent `with_level`/`with_file_name`/`with_version` and levels
  `MINIMUM`, `BASIC WL`, `BASIC`, `EN16931`, `EXTENDED`; `pdf_options={"factur_x": ...}`
  and `PdfProfile().with_factur_x(...)` select PDF/A-3b, reject other PDF/A
  profiles and encryption, embed `factur-x.xml` with `/Data` and the Factur-X
  XMP extension schema (`DocumentType`/`DocumentFileName`/`Version`/
  `ConformanceLevel`), and reject empty/oversized/DOCTYPE/ENTITY XML; CLI
  `--factur-x FILE`/`--factur-x-level LEVEL` (PDF only, forwarded in batch).
  `scripts/check_pdfa.py` adds a Factur-X PDF/A-3b veraPDF case; README,
  EN/PT-BR PDF/signing/backends/cookbook guides and the migration hub document
  that the application supplies the CII XML and validates it with external
  Factur-X tooling (markers are not certification).

**Guides and agents**
- **Agent skill and validation/e-invoicing recipes** - **done (2026-12-21)**:
  bundled `SKILL.md` documents the `components.jinja` macros (`cover`,
  `kpi_grid`, `signature_block`, `disclaimer`), consolidated validation options
  (`validate_payload`, `validate_project_summary`, CLI `validate --json`),
  `migrate jrxml`, Factur-X/ZUGFeRD and `diff_payloads`; EN/PT-BR cookbook adds
  a CI validation gate recipe (CLI JSON + MCP `validate_payload`) and expands
  the Factur-X hybrid invoice recipe (application-loaded CII XML, PDF/A-3b,
  CLI/API and external validation); migration hub, MCP guide, agent-skill pages
  and toolbox/llms output cross-link the recipes, with skill/doc tests.

**Deliberately not proposed**
- No bundled CII XML schema/Schematron validator or invoice XML generation
  from payload rows: the application owns the XML, and Factur-X validation
  stays external (veraPDF for PDF/A-3b plus Factur-X tooling for the XML).
- No arbitrary HTML/CSS import for migration and no new legacy-library runtime
  dependencies; PAdES remains a non-goal; HTML streaming stays deferred;
  Rust-specific WASM/PyO3 bindings and the differential parity harness stay
  outside the Python package.

**Suggested priority:** survey 13 items are complete; cut the 1.7.0 release.

### Evolution survey 14 (2026-12-21)

Fourteenth survey after survey 13 completed the Factur-X hybrid invoices and
the agent skill/cookbook refresh. The Rust port has since closed its own Python
parity gaps (`Report` Markdown/JSON/JSONL exports, `formatter_for` and root
`match_rule`/`sparkline_text` helpers, `meta.style` validation and XLSX
rendering, Excel/XML input options) and added three capabilities Python does
not expose yet: QR generation in the CLI/MCP, `init --from` payload inference
and a broader performance smoke gate. Python already matches the behavioral
parity items above (including `components.jinja`, `meta.style`, the Excel/XML
input options and `Report` exports), so the gaps below keep the Python
contracts and optional extras unchanged.

**Rust parity**
- **QR generation in the CLI and MCP** - **done (2026-12-21)**: `isis-report
  qr VALUE` (alias `barcode`; `--scale`, `--border`, `--dark`, `--light`,
  `--error l|m|q|h`, `-o FILE`, `VALUE=-` reads stdin) and the MCP `qr_code`
  tool expose the existing `qr_code` helper as SVG text; `[barcode]`/segno
  stays optional (missing extra returns exit 2 / `isError: true` with the
  install hint), `qr_code` raises field-aware `InputError` paths
  (`value`/`scale`/`border`/`dark`/`light`/`error`), and completions/man,
  toolbox/llms, agent skill, cookbook, MCP docs and tests are updated.
- **Scaffold from real data (`init --from`)** - **done (2026-12-21)**:
  `isis-report init [DIR] --from FILE` infers `payload.json` from CSV, Parquet
  (needs `[arrow]`) or Excel (`.xlsx`/`.xlsm`, needs `[xlsx]`) with `--sheet`,
  `--delimiter` and `--sample-rows` (default 5): title from the filename, flat
  layout labels/masks/alignment (`str`/`int`/`float`/`bool`/`date`), sampled
  rows and a README note; unsupported extensions, missing files, empty data and
  invalid sample rows exit 2, while missing optional extras report the install
  hint; README, loading-data/CLI recipes, toolbox/llms, agent skill and tests
  are updated.

**Quality and performance**
- **Performance gate expansion** - **done (2026-12-21)**:
  `bench/bench.py --check` adds budgets for `generate_markdown`,
  `generate_json`, `generate_jsonl`, validation/preparation and optional
  `qr_code` (skipped with a message without `[barcode]`), plus 100k-row
  CSV/Markdown/JSON/JSONL/XLSX/HTML/text workloads in `bench_budgets.json`;
  `--memory-check` adds 100k-row heap budgets for Markdown/JSON/JSONL export,
  the phase table includes them, and README documents the expanded workload.

**Deliberately not proposed**
- No vendored QR encoder or base-package dependency for QR codes (stay on the
  optional `[barcode]` extra/segno); no new required Parquet/Excel dependencies
  for `init --from` (reuse the optional adapters and fail clearly).
- No PAdES, bundled CII XML schema/Schematron validator, arbitrary HTML/CSS
  importer, HTML streaming or Rust-specific WASM/PyO3/differential harness
  items (unchanged non-goals).
- No Python exporter rewrite for parity with Rust micro-optimizations; the
  performance item is a regression gate, not a port.

**Suggested priority:** survey 14 items are complete; cut the 1.7.0 release.

### Evolution survey 15 (2026-12-21)

Fifteenth survey after `1.7.0` shipped the survey 6-14 work. The Rust port has
since closed its remaining Python parity gaps (`Report` Markdown/JSON/JSONL
exports, formatting helpers, input options, PDF backend selection and
WeasyPrint validation, expanded benchmarks and coverage) without adding a new
surface Python lacks. Python's remaining gaps are exposing existing library
capabilities through the CLI and MCP, making DOCX export as reproducible as
PDF/XLSX and widening CLI inputs beyond text. The ideas below keep the Python
contracts, optional extras and fail-closed security boundaries unchanged.

**CLI options**

- **CLI PDF compliance, encryption and reproducibility flags** - **done
  (2026-12-21)**: `isis-report generate` accepts `--pdf-a` (eleven profiles),
  `--pdf-ua`, `--pdf-ua-2`, `--author`/`--subject`/`--keywords`, repeatable
  `--attach PATH` (file name from the path, deterministic MIME map with
  octet-stream fallback), `--user-password-env`/`--owner-password-env` with
  `--permissions` (`all`/`none` or comma-separated operations, accepting
  hyphenated aliases) and `--reproducible`; PDF-only flags exit 2 for other
  formats, conflicts and missing/empty env variables fail early before batch
  generation, passwords never appear in argv/logs/errors, `--reproducible`
  forwards to PDF/XLSX and rewrites DOCX zip timestamps/core dates, and options
  forward through batch generation. Completions/man, README, EN/PT-BR guides,
  toolbox/llms, agent skill, threat model and tests are updated.
- **CLI Excel, Parquet and XML inputs** - **done (2026-12-21)**:
  `generate`, `render`, `serve`, `diff` and `validate` accept `.xlsx`/`.xlsm`
  (via `from_excel`, with `--sheet`), `.parquet` (via `from_parquet`) and
  `.xml` (via `from_xml`, keeping its DOCTYPE/entity rejection and byte cap),
  plus `--input-format xlsx|parquet|xml` and batch/directory discovery;
  optional `[xlsx]`/`[arrow]` extras remain optional and missing extras exit 2
  with the install hint (including `validate`). README, EN/PT-BR loading-data
  and CLI recipes, toolbox/llms, agent skill and tests are updated.

**Documents and agents**

- **MCP `export_docx` and prompt parity** - **done (2026-12-21)**: the stdio
  server exposes `generate_docx` as `export_docx`, returning JSON
  `{mime_type, size, base64}` with
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
  through `_binary_tool_result`, quotas and field-aware errors; a missing
  `[docx]` extra returns `isError: true` with the install hint. The
  `render_report` prompt format list, agent skill, MCP/cookbook/toolbox/llms
  docs and tests include DOCX.
- **DOCX options and async parity** - **done (2026-12-21)**: `generate_docx`,
  `generate_docx_from_toon` and `Report.export_docx` accept
  `docx_options={"reproducible": True}` (field-aware `ExportError` validation),
  rewriting the zip with fixed timestamps (`1980-01-01`) and core dates like
  `_make_reproducible` for byte-stable exports; the API gains async
  `agenerate_docx`/`agenerate_docx_from_toon` wrappers, `DocxOptions` is
  exported, and the CLI `--reproducible` flag routes DOCX through the public
  option. Existing default DOCX output stays compatible; README, EN/PT-BR
  text-exports docs, API snapshots and tests are updated.

**Deliberately not proposed**
- No password on argv and no secret logging in CLI encryption; no new
  encryption algorithm or option (`encrypt_metadata` remains as-is), no PAdES.
- No new required dependencies for CLI inputs: Parquet/Excel reuse the optional
  `[arrow]`/`[xlsx]` extras and XML uses the standard library parser with the
  existing DOCTYPE/entity rejection.
- No MCP PDF rendering or network access; no new MCP transport; no bundled CII
  XML schema/Schematron validator, arbitrary HTML/CSS importer or HTML
  streaming (unchanged non-goals).
- No Rust-specific WASM/PyO3 bindings or differential parity harness; DOCX
  remains Python-only and Rust-specific micro-optimizations are not ported.

**Suggested priority:** survey 15 items are complete; cut the next release.

### Evolution survey 16 (2026-12-21)

Sixteenth survey after the four survey 15 items landed (CLI PDF and input
options, MCP `export_docx`, DOCX options/async parity). The Rust port has since
added PDF structure/inspection/pool test coverage and attached fields to the
remaining error call sites without adding a new user-facing surface. The
remaining gaps are document polish (Office metadata and DOCX styling), time-
aware formatting, broader scaffolding inputs and custom-template access for
agents; the ideas below keep the existing contracts and optional extras
unchanged.

**Documents and Office**

- **Office document properties** - **done (2026-12-21)**: XLSX workbook
  properties and DOCX core properties follow `meta` (`title`, `sub_title` as
  subject, `company` as creator/author, `source_note` as description/comments
  and `locale` as language; empty values omitted) without changing cell
  content, and `reproducible` still normalizes the zip/document dates after the
  properties are set. The optional native XLSX core 0.5.0 writes the same
  properties (`supports_workbook_properties`; older cores fall back to
  openpyxl), with README, EN/PT-BR text-export/CLI guides, native-core docs and
  openpyxl/python-docx tests.
- **DOCX styling and table layout** - **done (2026-12-21)**: `meta.style`
  (header/title/subtitle/summary colors, background, bold and italic) and the
  `meta.theme`/`meta.accent_color` brand color style DOCX headings, table
  header rows and summary rows; table header rows are marked to repeat across
  pages (`tblHeader`) and field `width` (`%` of usable page width, `ch` as
  0.1 in per character, or physical units) maps to Word column widths, keeping
  the default document readable. README, EN/PT-BR text-export/shaping guides,
  agent skill and tests inspect runs, fills and column widths.

**Formatting**

- **Time and datetime masks** - **done (2026-12-21)**: `time` and `datetime`
  join the built-in Babel/CLDR masks, time-only literal patterns (`HH:mm`,
  `HH:mm:ss`) and combined date/time patterns route through
  `format_time`/`format_datetime`, and field `timezone` (IANA name via stdlib
  `zoneinfo`) converts datetime values (aware datetimes keep their offset unless
  overridden; naive datetimes are treated as UTC when converting) while the
  existing `date` behavior is preserved. Invalid/unavailable timezones fail
  closed with field-aware `LayoutError`/`FormattingError` paths; the locale
  matrix, payload schema example, README/EN/PT-BR guides, skill and tests are
  updated.

**Scaffolding and agents**

- **`init --from` for JSON, JSONL, Markdown and XML** - **done
  (2026-12-21)**: `isis-report init --from FILE` accepts raw JSON rows (lists or
  single row objects), JSONL, Markdown tables and XML root children through the
  existing `from_json`/`from_jsonl`/`from_markdown`/`from_xml` adapters,
  reusing the layout inference, sample rows and README flow; full report
  payload JSON is rejected with a hint to use it directly, XML keeps
  DOCTYPE/entity rejection and the byte cap, `--sheet` remains Excel-only and
  `--delimiter` CSV-only. README, EN/PT-BR loading-data/CLI recipes,
  toolbox/llms, agent skill and tests are updated.
- **MCP custom template rendering** - **done (2026-12-21)**: `render_html`
  accepts optional `template_dir`, `template_name`, `inline_css` and
  `interactive` and maps them to `render_html(payload, ...)`; `template_dir`
  stays trusted local configuration (like `lint_template`/`validate_payload`),
  never payload, and invalid argument types plus missing directories/templates
  and syntax errors raise field-aware tool errors (`structuredContent.field`).
  The `render_report` prompt mentions the custom-template options; the agent
  skill, README, MCP/custom-template/cookbook/toolbox/llms docs and tests cover
  custom templates.

**Deliberately not proposed**
- No new runtime dependencies: Babel and stdlib `zoneinfo` cover time/datetime
  formatting (system tzdata is expected); openpyxl/python-docx remain optional
  extras.
- No native Word charts/OOXML drawing injection, no DOCX page-break parity
  beyond the planned layout work, and no PDF rendering or new transport in MCP.
- No PAdES, bundled CII XML schema/Schematron validator, arbitrary HTML/CSS
  importer, HTML streaming, argv passwords or Rust-specific WASM/PyO3/
  differential parity harness (unchanged non-goals).

**Suggested priority:** survey 16 items are complete; cut the next release.

### Evolution survey 17 (2026-12-21)

Seventeenth survey after 1.8.0 shipped the survey 15-16 work and issue #429
(per-page PDF footer content). The footer configuration is now resolved in
`prepare_report` (`meta.footer` / `layout.$footer`, static text plus an
optional first-record field formatted with the usual `fmt` rules) but only the
PDF backends consume it; DOCX and XLSX exports ignore it.

**Document parity**

- **DOCX page footer parity** - **done (2026-12-21)**: render the resolved
  footer lines in Word section footers (one paragraph per line, linked to all
  sections), keeping the existing document body unchanged and without adding
  PDF-only branding/page numbers. Reuses the resolved `meta["footer"]` lines so
  static text and formatted first-record fields behave the same as PDF.
- **XLSX print footer parity** - **done (2026-12-21)**: emit the resolved
  footer text as an Excel worksheet print footer (centered, lines joined with
  ` | `; no PDF branding), keeping workbook metadata and cell content
  unchanged. Applied to data sheets where print setup is already configured;
  when a footer is present the openpyxl writer is used (native core fallback).

**Deliberately not proposed**
- No PDF-only page counters/branding injected into DOCX/XLSX, no HTML print
  `@page` footer injection, and no new footer templating language beyond the
  existing `text` + formatted field contract.
- No MCP PDF rendering, no argv passwords, no runtime dependency additions and
  no Rust-port-specific parity harness.

**Suggested priority:** survey 17 items are complete; cut the next release.

### Evolution survey 18 (2026-12-21)

Eighteenth survey after survey 17 completed footer parity in PDF, DOCX and the
openpyxl XLSX path. The resolved `meta.footer` / `layout.$footer` is still not
carried by the native XLSX fast path, and Summary/Notes sheets do not receive
print setup/footer.

**XLSX footer follow-up**

- **Native XLSX footer support** - extend `isis-report-core` to accept resolved
  print footer text and emit it for sheets, so the fast path no longer falls
  back to openpyxl when `meta.footer` is present; keep the openpyxl fallback
  for older cores that do not advertise footer support.
- **XLSX Summary/Notes print setup and footer** - apply the same print footer
  (and, where sensible, repeat-header/freeze setup) to Summary and Notes sheets
  so printed workbooks carry the resolved footer consistently across exported
  sheets, without changing cell content.

**Deliberately not proposed**
- No PDF branding/page counters in XLSX/DOCX/HTML, no new footer templating
  language, and no workbook-wide header images/macros.
- No runtime dependency additions.

**Suggested priority:** Native XLSX footer support, XLSX Summary/Notes print
setup and footer.

### Evolution survey 19 (2026-12-22)

Nineteenth survey after survey 18 and the architecture refactor slices. The
codebase shipped the 1.8.0 footer work, the architecture model doc and internal
refactors (validation/options/XLSX/native capability adapter), but 1.9.0 is not
cut, dependency PRs/alerts remain open and adoption packaging is still manual.

**Release and supply-chain hygiene**

- **Cut 1.9.0** - **done (2026-12-22)**: release notes/changelog/version
  prepared and published as 1.9.0 (tag/workflow), with the post-release
  Docker/docs pin PR merged.
- **Dependabot/security alert triage** - rebase or supersede stale dependency
  PRs, resolve the open dependency vulnerability alerts, and keep CI green
  (no bypass of required checks; fork PRs follow the same-repo integration
  rule).

**Architecture completion**

- **Finish step 6 (thin adapters)** - **done (2026-12-22)**: shared option/limit
  normalization is centralized in `options.py` and `validation.py` and reused by
  MCP and service-facing validation paths; CLI keeps argparse typing but uses the
  same limit normalization contract, preserving field-aware errors and public
  API behavior.
- **Native XLSX footer capability end-to-end** - **done (2026-12-23)**:
  `isis-report-core` advertises `supports_print_footer` and emits the resolved
  footer on every sheet (tables, Summary and Notes); older cores fall back to
  openpyxl when a footer is present.

**Adoption and product**

- **1.9.0 distribution package** - local LinkedIn PT-BR/EN release curation,
  release notes highlights and a short demo/cookbook path (receipt footer,
  batch CSV->PDF, CI validation) aligned with the published version.
- **Agent/compliance use-case packaging** - cookbook and migration examples for
  MCP validation/render flows, Factur-X/compliance validation and "first
  success in 5 minutes" (`init`, Action, Docker, sample payloads).

**Deliberately not proposed**
- No new runtime dependencies for the release/hygiene work; optional extras
  remain optional.
- No server/daemon mode, no public PDF MCP rendering, no secrets in argv/logs,
  and no bypass of branch protection or required checks.

**Suggested priority:** Dependabot/security alert triage, native XLSX footer
capability end-to-end, 1.9.0 distribution package.

### Performance optimization plan (2026-12-22)

Profiling-driven performance work for large payloads and high-volume exports.
The baseline is `bench/bench.py` (`--check`, `--memory-check`) and the existing
budget files; every item must be measured before/after and keep output parity.

**Shaping and validation**

- **Single-pass layout shaping** - **done (2026-12-23)**: `build_report` caches
  parsed layout nodes and child-row lists per build, evaluates all `visible_when`
  conditions per level in one row pass, computes aggregates over each sibling row
  set in one pass (with dedicated handling for decimal/`distinct`/`count`), and
  resolves color/data-bar/relative domains from one numeric scan per target;
  local 100k-row profiles improved flat shaping from ~0.35s to ~0.15s median and
  nested (2000 x 50) from ~0.16s to ~0.09s, with identical output and
  `bench --check`/`--memory-check` green.
- **Lower allocation/copy pressure** - **done (2026-12-24)**: `filter_rows()`/`sort_rows()`
  return the original list on no-op paths, and `with_meta_defaults()` only copies
  metadata when it actually injects/normalizes a value; running balance keeps
  copy-on-write for missing specs. Behavior/no-caller-mutation preserved;
  `pytest`, `bench --check` and `bench --memory-check` stayed green.
- **Quota size estimation** - **done (2026-12-23)**: `validation._payload_size()`
  measures payload JSON bytes by consuming `JSONEncoder(sort_keys=True, default=str).iterencode(...)`
  incrementally and stops as soon as `max_bytes` is exceeded, so oversized
  payloads fail closed without building the full serialized string.

**Formatting and export**

- **Column-oriented formatting fast paths** - pre-resolve mask/locale/currency/
  timezone/rounding/substitutions per column and fast-path common Python types
  (`None`, `bool`, `int`, `float`, `str`) to cut per-cell overhead.
- **XLSX native-capability expansion** - extend the native core/capability
  adapter so footer/print-setup and other supported features avoid openpyxl
  fallback; in openpyxl paths reuse styles and minimize per-cell object work.
- **Streaming-friendly exports** - prefer incremental CSV/JSONL/text writing for
  large datasets and avoid building intermediate strings where a stream API
  exists.

**Measurement**

- **Profiling workflow** - capture cProfile/py-spy hotspots for 100k-row cases,
  record median time and peak heap/RSS deltas, and only land optimizations that
  keep `bench --check`/`--memory-check` green.

**Deliberately not proposed**
- No behavior changes to formatting, totals, ordering or escaping.
- No new runtime dependency for performance; optional profiling tools stay
  developer-only.

**Suggested priority:** Lower allocation/copy pressure, column-oriented formatting
fast paths, XLSX native-capability expansion.

**Hotspot analysis (2026-12-23)**: code-level evidence for the items above,
ordered by expected impact on large payloads.

- **Quota `max_bytes`** - **done (2026-12-23)**: `validation.py` now measures
  payload JSON size incrementally via `JSONEncoder.iterencode(...)` and raises as
  soon as the `max_bytes` limit is exceeded, avoiding the full `json.dumps`
  string allocation.
- **XLSX double formatting** - `exporting/xlsx/workbook.py` calls `_iter_rows`
  twice per table (width pass, then write pass), and each pass runs
  `field_text`/`_native_value`/`_guard_formula` per cell
  (`exporting/xlsx/cells.py`); reuse the converted rows or compute widths
  incrementally.
- **XLSX per-cell style objects** - `Font(...)`/`PatternFill(...)` are rebuilt
  for every styled cell in `workbook.py`; cache by style combination.
- **Repeated row scans in layout** - `_apply_color_domains` and
  `_visible_fields` (`layout/fields.py`) scan all sibling rows per field, and
  `_collect_summary` (`layout/build.py`) re-traverses the whole tree right after
  `_build_layout`; aggregates scan rows again per aggregated field.
- **Per-cell formatting dispatch** - `format_value` (`formatting.py`) re-resolves
  mask/locale/currency for every cell even though the cached helpers already
  exist; pre-resolve per column and fast-path common Python types.
- **Defensive copies** - **done (2026-12-24, partial)**: no-op filter/sort paths
  avoid list copies and `with_meta_defaults()` copies only on actual mutation;
  remaining copy pressure is limited to cases that still require defensive
  copies (e.g. running-balance row materialization when specs are active).
- **Smaller items** - `render_csv` accumulates the whole output in memory
  (`write_csv` is already streaming); image validation repeats per identical
  value (`validate_image_fields`); the sync/async/from_toon wrappers in `api.py`
  are repetitive (maintainability).
- **Already efficient (keep)** - streaming CSV/JSONL writers, per-column number
  formats, and native XLSX paths that avoid openpyxl when the core supports the
  capability.

### Adoption
- **Distribution (in progress)** - 1.0.0 is out; the distribution kickoff used
  0.16.0. Published: r/coolgithubprojects post + first comment, the
  0.16.0/0.17.0 LinkedIn posts in EN and PT-BR, and the 1.0.0 LinkedIn EN post
  (2026-12-01); the 0.18.0 EN slot was replaced by 1.0.0. The 1.0.0 PT post is
  scheduled for 2026-12-02. The first native article is scheduled for
  2026-12-08 (PT) and 2026-12-10 (EN). Submitted: PyCoder's Weekly, the
  Console.dev beta pitch and the Python Bytes news item. Scheduled: the r/Python
  Showcase Thread (2026-12-04), citing 1.0.0. Hacker News blocked the Show HN
  under its temporary Show HN restriction (`/showlim`); no submission was
  created, so it remains pending. Also pending: Python Weekly (curator contact),
  Lobsters (invitation-only) and awesome lists (deferred until 1.0/traction).
  The GitHub Action, Dockerfile, Discussions and starter issues are done (see
  [Done](#done-2026-11-26)).

### Security & AI governance
- **Ongoing** — keep the AI-disclosure and security pages current; revisit
  formal AI BOM/OWASP LLM controls only if the library adds an AI runtime.

### 1.0 — packaging and contract
Tracked in the [1.0 milestone](https://github.com/thepaneb/isis-report-lib/milestone/1).

All scoped 1.0 issues are complete. `v1.0.0` was tagged and published on
2026-12-01 (PyPI, GitHub Release and GHCR), with the reproducible SBOM,
Sigstore attestations and the optional `[pdf]` extra.

- **1.1.0 (released 2026-12-10)** - RTL layouts, Polars/Arrow/DuckDB/DB-API
  input builders, text export, PDF metadata/PDF/UA/PDF-A-2b/3b/4, attachments,
  AES-256 encryption and encrypted-PDF reading, bench phase timings, property
  tests/docs drift and the experimental WeasyPrint backend; see
  `release-notes/1.1.0.md`.
- **1.2.0 (in preparation)** - the full PDF/A profile set plus PDF/UA-2,
  attachment reading and `inspect`, incremental CSV/XLSX writers with a
  write-only XLSX fallback, Excel tables, new chart kinds, in-cell data bars,
  typed errors and the published `isis-report-core`; see `release-notes/1.2.0.md`.

### PDF engine
- **Backends** — Chromium stays the default; the experimental WeasyPrint
  backend is behind the optional `[weasyprint]` extra (explicit `backend`
  option or `ISIS_REPORT_PDF_BACKEND`, capability errors, data-URI-only egress).
  The text and visual snapshots are in the ADR (page similarity; tagged and
  outline supported, RTL rejected; remaining footer-timestamp and vertical-flow
  gaps); an advisory Linux/Windows/macOS CI job covers the backend. See
  [ADR-0001](adr/0001-pdf-backends.md).
- **Compliance and protection** - post-processing adds PDF/UA-1/UA-2 markers,
  PDF/A-1b/2b/3b/4/4e/4f output intents and attachments, plus opt-in AES-256
  encryption with permissions. They are markers, not certification (validate
  with veraPDF); encryption conflicts with PDF/A/PDF/UA and is applied before
  signing. PDF/UA-2 (PDF 2.0) is supported through structure-tree repairs and
  combines with PDF/A-4; see
  [ADR-0004](adr/0004-pdf-compliance-encryption.md).
- **Native core** - a PyO3 + `rust_xlsxwriter` fast path is wired into the XLSX
  export when the extension is built: **7.9x** end-to-end on 100k rows
  (10.13 s → 1.29 s), with openpyxl fallback. It ships as the separate
  `isis-report-core` distribution behind the `[core]` extra; 0.1.0 is on PyPI
  with Linux/macOS/Windows wheels (the extra applies from the next release).
  Triggers and alternatives in [ADR-0002](adr/0002-native-core.md).

### Continuous
Adapters: Polars, Arrow, DuckDB and DB-API builders shipped. PDF/A, PDF/UA,
attachments, AES-256 and encrypted-PDF reading ship in 1.1.0 behind the `[pdf]`
extra. PAdES remains a non-goal.

### Contributor issues
The issues below are scoped for external contributions. `good first issue`
means no prior context is needed; `help wanted` items are larger or need a
specific integration. Each issue lists the files and acceptance criteria, and
the CI gate is the same as for maintainers. Comment on the issue before
starting to avoid duplicate work.

- **Good first issues** — none open right now; #130 (CLI JSONL input) shipped
  in 1.0 and is closed.
- **Help wanted** — none open right now; #93 (RTL) shipped.

### Jev (local advisory)
Done: English reports/questions, `--auto-packs`, calibration harness,
remote release preflight, `scripts/jev_packs.py`, CI artifact + compact
comment and the monthly calibration reminder.
Future (only with demand): a `data` pack (determinism/locale/rounding/mutation)
and an `async` pack (cancellation/timeouts/browser lifecycle); add them only if
recurring findings justify the extra passes and calibration. Also consider a
CI cost budget and an explicit `OPENCODE_API_KEY` rotation policy.

## Done (2026-12-01)

- **1.0.0 release** - optional `[pdf]` extra, support/deprecation policy,
  required Windows/macOS PDF smoke, `Production/Stable`, CLI JSONL and the
  opt-in PDF debug dump; **464 tests**, **98.75%**.
- **PDF smoke required + Production/Stable** - the Windows/macOS smoke is part
  of `gate`, and the classifier is now `Development Status :: 5 -
  Production/Stable`; closes #149.
- **Support/deprecation policy** - `SUPPORT.md` and `docs/support.md` define the
  last-two-minors window, Python 3.11+, the one-minor warning and the security
  exception; closes #148.
- **Optional `[pdf]` extra** - Playwright is lazy-imported; PDF generation
  requires `isis-report-lib[pdf]`, while HTML/XLSX/CSV/text exports stay
  browser-free; closes #147.
- **Opt-in PDF debug dump** - `debug_dir`/`--debug-dir` writes the rendered
  HTML, a full-page PNG and a Playwright trace with a 50 MiB per-artifact cap;
  closes #150.
- **PT-BR user guide** - full Portuguese translation of `docs/guide.md`, with
  the PT-BR index/quickstart notices updated; closes #133.
- **Bench phase timings** - `bench/bench.py` prints median/min/max for shaping,
  HTML rendering and CSV/XLSX export while `--check` keeps the CI budgets;
  closes #135.
- **Polars adapter** - `from_polars(df, meta, layout)` with the optional
  `[polars]` extra, NaN/null normalization and dates/datetimes preserved;
  closes #134.
- **RTL layouts** - `meta.direction="rtl"` sets the document direction and
  logical table/crosstab/image alignment; invalid values fail closed;
  closes #93.
- **Property tests + mutation smoke** - Hypothesis invariants run in CI for
  formatting, layout totals/order, TOON parsing, HTML escaping and `verify_pdf`;
  `scripts/mutation_smoke.py` runs mutmut locally on the text sanitizer
  (advisory, 10/12 mutants killed; the 2 survivors are equivalent).
- **Docs/wiki drift check** - `scripts/check_wiki_drift.py` validates a curated
  fact list across README/docs/wiki; a weekly/manual workflow reports gaps
  without gating PRs.

## Done (2026-11-30)

- **0.18.0 release** - PDF fidelity/operability options (`print_background`,
  `scale`, `page_ranges`, width/height, timeout; blocked service workers and
  redacted logs; closes #131/#132), `from_jsonl`, CLI `--version`, PT-BR docs;
  **436 tests**, **98.70%**.
- **`from_jsonl`** - newline-delimited JSON input builder with line-numbered
  validation and the docs/API reference updated; closes #91.
- **Security hardening** - Dependabot alerts/security updates enabled; the
  Semgrep SARIF upload now drops in-source suppressions, closing #122/#125.
- **Roadmap hygiene** - PDF backends, Playwright enrichment and the native core
  moved to [ADRs](adr/index.md); the roadmap now tracks decisions, not designs.
- **Windows/macOS PDF smoke** - CI renders a real PDF on both OSes (Python
  3.14, Chromium without `--with-deps`); advisory until the matrix stabilizes.
- **CLI `--version`** - `isis-report --version` prints the installed package
  version; closes #90.
- **PT-BR documentation foundation** - `docs-pt-br/` + `zensical.pt-br.toml`,
  Portuguese nav, language selector and a shared Pages deploy; closes #99.

## Done (2026-11-27)

- **0.17.0 release** — security redaction, AI usage/security disclosure, safe
  visible-only text export and GHCR image `:0.17.0`; **404 tests**, **98.66%**.
- **0.16.0 release** — runnable demo, PT-BR quickstart, GHCR image
  (`ghcr.io/thepaneb/isis-report-lib:0.16.0`), curated release notes and the
  Docker runtime lock at 0.16.0; **387 tests**, **98.66%** coverage. The GitHub
  release is immutable and attested; the GHCR image is public.
- **Distribution kickoff** — r/coolgithubprojects post + first comment,
  Console.dev beta pitch, Python Bytes news item, PyCoder's Weekly form and the
  0.16.0 LinkedIn posts in EN and PT-BR. HN and r/Python are scheduled; the
  remaining channels are tracked under Adoption.
- **Security P0** — payload values are no longer included in validation errors
  or logs; AI agents have explicit untrusted-content/prompt-injection/secrets
  rules in `AGENTS.md`.
- **AI governance** — `AI_USAGE.md`, CONTRIBUTING/PR-template disclosure, the
  docs security page and `security.txt`; AI-ingestion and
  prompt-injection guidance in `SECURITY.md`.
- **Visible-text export** — `render_text`/`arender_text` (and `.toon` variants)
  return a visible-only, sanitized text export with a `REPORT DATA` boundary;
  prompt-injection and invisible-Unicode regression tests.

## Done (2026-11-26)

- **Media and contents** — `image` sections (data-URI PNG/JPEG/WebP/GIF with
  `alt`/`caption`/`width`/`align`), `meta.logo`, `meta.watermark` (string or
  object) and `toc` sections with internal links. Images are payload-only
  (2 MiB decoded max; SVG rejected); the TOC is link-based, not page-numbered.
- **Native XLSX charts** — chart sections keep the label/value table and gain a
  native bar/line/pie/donut chart, including horizontal bars.
- **PDF outline** — bookmarks from the headings by default; the outline
  implies a tagged PDF and `pdf_options={"outline": False}` opts out.
- **Adoption surface** — issue forms, pull-request template, Discussions and
  five starter issues (#89–#93: PT-BR quickstart, `--version`, `from_jsonl`,
  Windows/macOS CI and RTL); #89 is closed, #90–#93 remain open.
- **PT-BR quickstart** - `docs-pt-br/quickstart.md` (moved from `docs/pt-br/`),
  scoped with a notice that the full documentation stays in English; the
  two-build foundation landed in #99.
- **Fork PR SARIF** — docs-only fork PRs get trusted empty GuardDog, Semgrep and
  CodeQL analyses; code- or dependency-changing forks require a same-repo
  integration branch.
- **Distribution** — composite GitHub Action (`.github/actions/render`) and a
  Dockerfile with Chromium/fonts, including an example workflow; shipped in
  v0.15.1.
- **Runnable demo** — `demo/` with a board-pack payload and a renderer for
  PDF/HTML/XLSX/CSV, plus CLI, Docker and GitHub Action instructions.

## Done (2026-11-25)

- **Output gallery** — `docs/gallery.md` with real PDF/HTML/XLSX/CSV and PNG
  covers, generated by `scripts/gen_gallery.py` from `examples/board_pack.py`.
- **Comparison page** — `docs/comparison.md`, an honest matrix and "when to
  choose" for WeasyPrint, ReportLab and fpdf2.
- **API reference** — `docs/api.md` generated from the public docstrings by
  `scripts/gen_api_docs.py` (`--check` detects drift).
- **Docs drift fixed** — ASVS 5.2.2 is Pass with the operator caps; the
  "mandatory review" wording in 1.10.1/10.2.3 and the opt-in quota note are
  gone; `Signed-Releases` updated to 8.

## Structural Scorecard limits (accepted)

`Code-Review` and `Contributors` stay at 0 until a second reviewer or
organization contributes; `Maintained` rises on its own 90 days after repo
creation; `SAST` is 10. `CII-Best-Practices` is 5 (Passing); Silver (7) and Gold
(10) are optional and Gold needs a second maintainer. `Signed-Releases` is **10**
after v0.18.0: the five releases in the window (v0.15.0–v0.18.0) are immutable
and attested.

`Branch-Protection` is 4. The remaining gaps — required approvers, stale-review
dismissal, CODEOWNERS review and last-push approval — need a **second human
reviewer**. Enabling them without one either deadlocks merges (self-approval is
not a review) or is cosmetic, so the ruleset stays as is and the limit is
accepted; revisit if a co-maintainer joins.

## Done (post-v0.13.0)

- **Stricter defaults (decided)**: operator quota caps are on by default (1M
  records / 64 MiB; payload `meta.limits` may only tighten; `limits={}` or
  `--unlimited` opts out); HMAC keygen/sign require **≥32 bytes** (verify still
  accepts legacy short keys with a warning); LGPL/MPL remain allowed (weak
  copyleft; MPL appears via `certifi`/`pathspec` in the CI toolchain).
- **Socket Security (advisory)**: GitHub App installed on `isis-report-lib`
  only (organization `thepaneb`); it scans dependency/manifest changes and
  reports on PRs. The Socket check is **not** a required check — GuardDog
  remains the blocking supply-chain gate.
- **ASVS 7.3.1 log encoding**: `logging_utils.log_value` escapes CR/LF/tabs,
  ANSI/control characters and Unicode separators; the package logger installs
  `LogEncodingFilter` as a safety net. Applied to the egress host and service
  name, with tests for injection and no double encoding. ASVS 7.3.1 now Pass.
- **Release immutability**: enabled on the repository; `publish.yml` now runs
  on the tag push, attaches wheel/sdist/SBOM/SLSA `provenance.intoto.jsonl` to
  a **draft** release, uploads to PyPI and publishes the release **last**
  (immutable releases lock assets at publication). v0.13.0's wheel, sdist and
  real SLSA provenance were backfilled; v0.13.1 shipped through the new flow
  (immutable, all assets). Scorecard `Signed-Releases` confirmed 7 after
  v0.13.1. v0.12.0 predates the attestations; it drops out of the last-5
  window as new releases ship.
- **OpenSSF Best Practices badge (Passing)**: self-certified at
  [bestpractices.dev/projects/17047](https://www.bestpractices.dev/projects/17047);
  all Passing MUST/SHOULD criteria met (63 Met, 5 N/A). Scorecard
  `CII-Best-Practices` lifts 0 → 5 on the next scan.
- **Fuzzing**: Atheris targets for the untrusted-input parsers (`.toon`, JSON
  payload envelope, layout specs), run time-boxed on every PR and deeper
  weekly; the first runs found and fixed three real crash paths (scalar nested
  group value, scalar top-level record, malformed `sections` layout). Scorecard
  `Fuzzing` confirmed 10.
- **Hash-pinned CI dependencies**: every workflow installs tools from
  `pip install --require-hashes` locks (`.github/requirements/requirements-*.txt`,
  `docs/requirements-docs.txt`), regenerated by `scripts/lock-requirements.sh`
  (uv, universal, py3.11); the project itself installs editable with
  `--no-deps`. Scorecard `Pinned-Dependencies` confirmed 10.

## Done (v0.12.0 → v0.13.0)

- **Secret scanning**: Gitleaks workflow on PR/push/weekly (working tree + history, digest-pinned image, SARIF) plus an optional pre-commit hook; ASVS 10.2.3 now Pass.
- **User guide**: task-oriented walkthroughs on the docs site (`docs/guide.md`), README kept as exhaustive reference.
- **Strict payload envelope**: raw dicts validated against the canonical `ReportPayload` schema (known top-level/meta keys, correct types) fail-closed in `prepare_report`; ASVS 13.2.2 now Pass.
- **Supply-chain layer 2**: CodeQL advanced setup, dependency-review PR gate, GuardDog malicious-package scan with SARIF, `pip-licenses` copyleft gate, docs-deps `pip-audit`, Sigstore attestations (SLSA provenance + SBOM) on every release.

## Done (v0.11.0 → v0.12.0)

- **Documentation site (polish)**: Zensical + GitHub Pages (`docs.yml` build/deploy, unified landing as `docs/index.md`, Standards/ASVS/Roadmap/Changelog/Security discoverable with search, strict link-checked build).

- **Configurable payload size quotas (DoS hardening)**: opt-in `meta.limits`
  (`max_rows`/`max_bytes`) enforced fail-closed in `prepare_report` for every
  output (CLI `--max-rows`/`--max-bytes`); ASVS 12.1.1 now Pass.
- **Outbound network allow-list for Chromium (defense in depth)**: outbound
  http(s) denied by default via per-page route aborting, opt-in `allowed_hosts`
  (API/CLI only, never payload); ASVS 12.6.1 now Pass.
- **Semgrep SAST gate**: `semgrep.yml` CI job (PR/push/weekly, `p/default` + 8
  custom rules locking `STANDARDS.md` §3.2–§3.3, SARIF to code scanning,
  required in branch protection); ASVS 10.1.1 now Pass. Drive-by: `publish.yml`
  tag interpolation via env, `charts.py` exemption documented, Dependabot
  7-day cooldown.
- **CycloneDX SBOM as a release artifact**: `sbom.json` (CycloneDX 1.6,
  reproducible) generated in an isolated env from the release wheel and
  attached to every GitHub Release (stable + prerelease); ASVS 14.2.5 now met.
- **Signing key rotation**: `verify_pdf` accepts `{key_id: key}` mappings
  (envelope `key_id` selects first) and ordered key lists; CLI `verify`
  takes repeatable `--key-file`. Rotation runbook in `STANDARDS.md` §3.3.

## Done (v0.1.0 to v0.11.0)

- **v0.1.0–v0.2.0**: library extraction, dual sync/async API, CLI, Jinja2 + Playwright core.
- **Report parameters**: `meta.page`, `aggregate` (sum/count/avg/min/max), `$print_when`, `$order_by`, `visible`/`visible_when`, multi-table details.
- **Outputs**: XLSX (styled, print polish, data bars), CSV (locale, BOM), HTML/email (`inline_css`, CSS vars resolved, `lang`, `color-scheme`).
- **Composed documents**: `sections` (table/text/kpi/chart), running balances, dependency-free inline SVG charts + sparklines.
- **Data-first fidelity**: `missing_text`, `substitutions`, `empty_text`, footnotes + `source_note`/`source` (HTML list, XLSX `Notes` sheet, CSV `#` lines), locale-aware masks (`percent`/`currency`/`bool`/`date`), `median`/`distinct` aggregates, `color_scale` gradients.
- **Declarative analysis**: crosstab/pivot sections, compound rule conditions (`AND`, `between`, `contains`), `sparkline` masks, email-safe HTML.
- **Integrity**: HMAC-SHA256 + Ed25519 seals (`sign_pdf`/`verify_pdf`, `keygen`/`sign`/`verify` CLI) — a seal, not PAdES.
- **Throughput**: `generate_many` batch API, `bench/bench.py` with CI perf budgets.
- **Trust & supply chain**: Jinja autoescape + sandboxed env, no-JS browser context, formula-injection guard, total `verify_pdf`, recursion guards, `pip-audit` gate, SHA-pinned Actions, OIDC publishing, OSSF Scorecard, Codecov, `SECURITY.md`, `docs/STANDARDS.md`, `docs/ASVS.md` (OWASP ASVS 4.0.3 mapping, L1 target).

## Evolution roadmap (proposed, 2026-12-29)

Analysis-driven roadmap to evolve `isis-report-lib` without penalizing the
current architecture (payload-first library, no server, deterministic outputs).

### 1. Consolidate the core (short term, low risk) - IN PROGRESS
- **Performance with evidence**: keep recent gains (layout single-pass, quota
  size estimation, no-op copy reduction, CSV/Markdown formatter pre-resolution,
  XLSX style/format fast paths, image-validation dedupe) under
  `bench --check`/`--memory-check`; optimize only where profiling justifies it.
  *Status (2026-12-30):* perf budgets/memory checks exist (`bench/bench.py`);
  recent slices shipped with before/after evidence. Fresh run (2026-12-30):
  `bench --check` and `bench --memory-check` green (100k rows;
  shaping 4.7 MiB / 40 MiB budget, xlsx 54.0 MiB / 100 MiB).
- **Output parity matrix**: publish an explicit matrix of what is supported in
  PDF/HTML/XLSX/CSV/DOCX/JSONL/text (feature x format), with "supported / not
  supported / partial" and notes, to avoid surprises.
  *Status (2026-12-30):* first matrix published in `docs/format-parity.md`
  (EN/PT-BR). Keep it updated when features land.

### 2. Improve adoption (short/medium term)
- **First-success DX**: more copy-paste recipes for real cases (invoice,
  statement, board pack, audit), payload presets and starter templates.
- **Guided migration**: expand playbooks (Jasper/ReportLab/Styler) with
  equivalences and honest limitations.
- **Trust tooling**: promote `validate/lint/diff/inspect` as CI-ready gates
  (ready-made workflows and examples).

### 3. Product evolution (medium term, architecture-safe)
- **Document composition**: strengthen sections/components (cover, TOC, KPI,
  tables, attachments) with predictable pagination rules.
- **Preview experience**: faster local preview and better diagnostics
  (field/cause errors), while keeping the core library-only (no BI server).
- **Safe extensibility**: formalize plugin/section/formatter/backend contracts
  with validation/sandboxing (no unsafe surface expansion).

### 4. Strategic differentiators (long term)
- **Report-as-contract for AI/automation**: schema + validation + MCP/skill +
  text/RAG output for agent pipelines.
- **Compliance**: PDF/A, PDF/UA, signing, quotas and supply-chain as core
  differentiators.
- **Reproducibility**: same input producing consistent artifacts across channels.

### Trade-offs to avoid
- No BI/designer scope creep.
- No new feature without defined format parity (or explicit "not supported").
- Keep PDF engine optional/heavy path isolated; keep HTML/XLSX/CSV/text light.
- No breaking payload/layout semantics without gradual deprecation.

## Non-goals (deliberate)

PAdES signatures · WYSIWYG/visual report designer · scheduled bursting and
mail delivery (application layer) · server/daemon mode (library only) ·
ORM/query engine (inputs accept plain structures) · chart interactivity
(static SVG by design).

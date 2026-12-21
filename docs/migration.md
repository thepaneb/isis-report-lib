# Migration hub

Guides and helpers for moving an existing reporting stack to
`isis-report-lib`. Pick the source tool, port a small report first, validate the
payload and compare the output before retiring the old tool.

## Choose your source

| Source | Guide | Helper |
| --- | --- | --- |
| JasperReports (`.jrxml`) | [JasperReports migration](jasper-migration.md) | `isis-report migrate jrxml report.jrxml -o payload.json` (starter payload + inventory) |
| ReportLab | [Python report-library migration](python-migration.md) | before/after examples and the PDF comparison helper |
| WeasyPrint | [Python report-library migration](python-migration.md) | keep the HTML/CSS as a custom Jinja template if needed; PDF comparison helper |
| fpdf2 | [Python report-library migration](python-migration.md) | before/after examples and the PDF comparison helper |
| pandas Styler / Great Tables | [Cookbook recipes](how-to/cookbook.md) | payload mapping for formats, bars, gradients, rules, tooltips, footnotes, spanners and missing values |
| Rust port | [Migrating from the Python library](https://github.com/thepaneb/rust-isis-report-lib/blob/main/docs/migration-python.md) | shared payload contract and entry-point map |

## Common workflow

1. **Inventory** every report: inputs, outputs, schedule, consumers and whether
   it is still used. Retire dead reports instead of porting them.
2. **Keep a baseline**: capture redacted sample data as JSON or CSV and keep a
   legacy PDF per report for comparison.
3. **Port one payload**: use the starter scanner for JRXML or the concept maps
   in the Python migration guide. Validate it with
   `isis-report validate payload.json --json` or `validate_payload_summary`
   (see the [CI validation gate](how-to/cookbook.md#ci-validation-gate)
   recipe).
4. **Generate the outputs** from the same payload: PDF, HTML, XLSX, CSV,
   Markdown, JSON/JSONL, Parquet, DOCX or plain text.
5. **Compare PDFs**: use the migration comparison helper for any legacy PDF:

   ```bash
   python scripts/compare_migration_pdfs.py legacy.pdf report.pdf --out .jev/migration
   ```

   It always reports page counts and text similarity (via `pypdf`), and with
   PyMuPDF and Pillow installed also computes pixel similarity and saves
   side-by-side/diff page images plus `migration-report.md`. Use
   `isis-report diff` for comparisons between two isis-report payload outputs.
6. **Validate conformance** when needed: run veraPDF on the PDF/A or PDF/UA
   profiles you claim, inspect PDFs with `isis-report inspect` and
   `isis-report structure`, and test encryption or signing. For Factur-X/ZUGFeRD
   hybrid invoices, embed the application-loaded CII XML with `FacturX` or
   `--factur-x` (PDF/A-3b, `/Data` attachment and FX XMP extension schema) and
   validate the XML with external Factur-X tooling as well as the PDF with
   veraPDF; see the
   [Factur-X hybrid invoice](how-to/cookbook.md#factur-x-hybrid-invoice)
   recipe.
7. **Automate and decommission**: switch the schedule to the CLI, GitHub Action
   or Docker image, archive the old project read-only and remove its runtime
   once the new output is accepted.

## Related

- [How it compares](comparison.md) - honest matrix against WeasyPrint,
  ReportLab and fpdf2.
- [Toolbox](toolbox.md) - every executable surface, including `migrate` and
  the comparison helper.
- [Cookbook](how-to/cookbook.md) - copy-paste payload recipes, including a
  [CI validation gate](how-to/cookbook.md#ci-validation-gate) and a
  [Factur-X hybrid invoice](how-to/cookbook.md#factur-x-hybrid-invoice).
- [Troubleshooting](how-to/troubleshooting.md) - common errors and fixes.
- [Gallery](gallery.md) - real outputs from the example payloads.

# Migrating from JasperReports

JasperReports (.jrxml) is a page-oriented templating engine: you describe bands,
fields, expressions and styles, and the engine lays them out. `isis-report-lib`
is data-first: you send one payload (`meta` + `layout`/`sections` + `data`) and
choose the output (PDF, HTML, XLSX, CSV, Markdown, JSON, JSONL, Parquet or text).
The table below maps the usual JRXML concepts onto their equivalents.

| JasperReports | isis-report-lib |
|---|---|
| `.jrxml` report template | payload (`meta` + `layout` or `sections` + `data`); a Jinja template via `template_dir` when you need custom markup |
| `<parameter>` | a `meta` key or a field option |
| `<field>` | a `layout` field (`label`, `format_mask`, `alignment`, ...) |
| `<variable calculation="Sum">` | field `aggregate: sum` (add `decimal: true` for exact money) |
| `<group>` | a nested group in `layout` |
| group header band | fields of that level (`layout.<group>.<field>`) |
| detail band | a detail list (`layout.<group>.<child>`) |
| summary band | the `aggregate` footer (or `meta.summary_side`) |
| page footer band | `meta.footer` / `layout.$footer` (static text + optional formatted first-record field; PDF pages, DOCX section footers, XLSX print footers) |
| `<textField pattern="#,##0.00">` | `format_mask` literal pattern (`#,##0.00`, `MM/yy`) plus `rounding` |
| `BigDecimal` totals | field `decimal: true` (sum/avg and `running_balance`) |
| `printWhenExpression` | `$print_when`, field `visible_when` or `hide_if_missing` |
| column width | field `width: "12ch"` (or a percentage) |
| new page per group | `$page_break: "before"` or `"after"` |
| `<image>` from a file or URL | an `image` section with a data URI (paths and URLs are never read) |
| `<barcode>` / QR | generate it outside and pass a data URI (or `qr_code()` with the `[barcode]` extra) |
| `<crosstab>` | a `crosstab` section |
| `<subreport>` | extra entries in `sections` (`table`, `text`, `kpi`, `chart`, `image`, `toc`, `html`) |
| JasperReports Server / scheduler | the CLI, the Docker image or the GitHub Action |
| Java expressions | Jinja expressions (sandboxed) in templates; payload data is never executed |
| Locale and date formats | `meta.locale` (Babel/CLDR) and the mask patterns |

## Example

A JRXML report with a title, one order group, an item detail and a group total:

```xml
<title><band height="40"><staticText><text>Orders</text></staticText></band></title>
<field name="order" class="java.lang.Integer"/>
<group name="OrderGroup">
  <groupExpression>$F{order}</groupExpression>
  <groupHeader><band height="20"><textField>$F{order}</textField></band></groupHeader>
  <detail><band height="20"><textField>$F{amount}</textField></band></detail>
  <groupFooter>
    <band height="20"><textField pattern="#,##0.00">
      <textFieldExpression>$V{OrderTotal}</textFieldExpression>
    </textField></band>
  </groupFooter>
</group>
```

becomes:

```python
payload = {
    "meta": {"title": "Orders", "locale": "pt-BR"},
    "layout": {
        "orders": {
            "order": {"label": "Order", "format_mask": "int"},
            "items": {"amount": {"label": "Amount", "format_mask": "currency", "aggregate": "sum", "decimal": True}},
        }
    },
    "data": [{"orders": [{"order": 1, "items": [{"amount": 10.1}, {"amount": 20.2}]}]}],
}
generate_pdf(payload)
```

## What changes

- **Bands become a data shape.** There is no page-oriented band list: groups
  repeat their header, details and footer, and the engine handles pagination.
- **No expression language over data.** Field values are formatted with masks
  and aggregates; logic (filters, sorting) uses the declarative parameters
  (`$print_when`, `$order_by`, `visible_when`).
- **Images come as data URIs only**, by design: the renderer never reads a path
  or fetches a URL from a payload.

## What does not map

- Java code in expressions or scriptlets: there is no embedded scripting.
  Side effects belong in the application that builds the payload.
- Pixel-precise band positioning: the output is HTML/CSS-based, so layout is
  flow-based rather than absolute.
- Server-side scheduling and repositories: use the CLI, Docker or the GitHub
  Action.

## Security

JRXML expressions are code and run inside the JVM. Here, payload data is
untrusted and escaped, and templates are sandboxed Jinja - see
[STANDARDS](STANDARDS.md) §3.2. Never load templates from an untrusted source.

## Starter scanner

`isis-report migrate jrxml report.jrxml -o payload.json` safely scans a JRXML
file (DOCTYPE/entity declarations are rejected before parsing; Java expressions
are never evaluated) and writes a starter payload derived from `<field>`,
`<group>`, `<variable>` and text-field `pattern` hints. The CLI also prints
inventory entries (or returns `{payload, inventory}` with `--json`) for
constructs that need manual porting: scriptlets, subreports, charts, crosstabs,
barcodes, images, parameters, SQL queries, complex expressions and absolute
x/y/width/height layout.

```bash
isis-report migrate jrxml report.jrxml -o payload.json
isis-report migrate jrxml report.jrxml --json > migration-report.json
isis-report validate payload.json --json
```

The scanner is a starting point, not a renderer; validate and reshape the
payload with the checklist below.

## Migration checklist

A step-by-step playbook for moving one report at a time.

1. **Inventory** every JRXML report: data source, output format(s), schedule,
   consumers and whether it is still used. Retire dead reports instead of
   porting them.
2. **Rank** them: start with a small read-only report to learn the mapping, and
   keep the money-critical ones for after the first success.
3. **Capture sample data** for each report (redacted real rows) as JSON or CSV.
4. **Map the shape**: bands become groups/details, parameters become `meta`,
   variables become `aggregate` fields (with `decimal: true` for money), and
   subreports become extra `sections`.
5. **Port the fields**: `pattern` becomes a literal `format_mask` (plus
   `rounding`), conditional styles become `cell_rules`/`$row_rules`, column
   widths become `width`, and per-group page breaks become `$page_break`.
6. **Port the extras**: images as data URIs (`image` section), charts
   (`chart`), crosstabs (`crosstab`) and barcodes (generate the data URI
   outside, or `qr_code()` for QR).
7. **Compare side by side**: render the PDF and compare it with the legacy
   Jasper PDF using
   `python scripts/compare_migration_pdfs.py legacy.pdf report.pdf --out .jev/jasper-migration`
   (page counts, text similarity and optional pixel similarity/images; see
   [Verify the migration](python-migration.md#verify-the-migration)).
8. **Validate conformance** when you archive or need accessibility: run
   veraPDF against the PDF/A and PDF/UA profiles you claim.
9. **Automate** the new report: the CLI (or `isis-report serve` while
   iterating), a cron/systemd timer or the GitHub Action, and `sign_pdf` if the
   document needs a seal.
10. **Decommission**: keep the original JRXML archived read-only, then remove
    the Jasper server, its drivers and its schedule once the new output is
    accepted.

```bash
isis-report init my-report                  # payload + template + README
isis-report serve my-report/payload.json --open --watch
isis-report generate my-report/payload.json -o report.pdf
isis-report inspect report.pdf --json
```

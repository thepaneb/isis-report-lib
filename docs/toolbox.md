# Toolbox

Every executable surface of the project in one page. The machine-readable
index is [`toolbox.json`](toolbox.json) (kept in sync with the CLI by a test).

## Start a project

```bash
isis-report init my-report
isis-report init sales --from sales.csv --sample-rows 10   # infer payload from CSV/Parquet/Excel/JSON/JSONL/Markdown/XML
cd my-report
isis-report serve payload.json --open --watch
```

## Generate

```bash
isis-report generate payload.json -o report.pdf
isis-report generate payload.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
isis-report generate payload.json -o report.pdf --attach data.csv --pdf-a 3b --keywords "sales,2026"
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible
isis-report generate table.md -o report.pdf
isis-report generate ledger.xlsx --sheet Orders -o report.pdf   # needs the xlsx extra
isis-report generate orders.parquet -o report.pdf               # needs the arrow extra
isis-report generate orders.xml -o report.pdf
isis-report generate ledger.dat --input-format xlsx --sheet Orders -o report.pdf
isis-report generate payload.json -o report.xlsx
isis-report generate payload.json -o report.html --interactive
isis-report generate payload.json -o report.md
isis-report generate payload.json --format jsonl -o report.jsonl
isis-report render payload.json -o report.html --interactive
isis-report render payload.json --format text
```

## Explore and inspect

```bash
isis-report schema -o payload.schema.json
isis-report inspect report.pdf --json
isis-report inspect report.pdf --extract data.csv -o data.csv
isis-report structure report.pdf --json
isis-report validate my-report
isis-report validate payload.json --template-dir templates --template-name report.jinja --max-rows 10000 --json
isis-report lint templates/report.jinja --input payload.json
isis-report diff a.json b.json --format csv
isis-report chart chart.json -o chart.svg
isis-report qr "https://example.com/order/42" --error h -o qr.svg   # needs the [barcode] extra
isis-report completions bash -o isis-report.bash   # shell completions (bash/zsh/fish/powershell/elvish)
isis-report man -o isis-report.1                       # roff manual page (--format text for plain text)
```

## Migrate

```bash
isis-report migrate jrxml legacy.jrxml -o payload.json
python scripts/compare_migration_pdfs.py old.pdf new.pdf --out .jev/migration
```

Scan a JRXML report into a starter payload plus an inventory of manual work
(`--json` for `{payload, inventory}`), or compare a legacy PDF with the new
output (pages, text similarity and optional pixel similarity/images). See the
[Migration hub](migration.md) for all guides (JasperReports, Python
report libraries, Styler/Great Tables and Rust).

## Sign

```bash
isis-report keygen --kind ed25519 -o private.pem --public-out public.pem
isis-report sign report.pdf --key-file private.pem --alg ed25519 -o report.signed.pdf
isis-report verify report.signed.pdf --key-file public.pem --alg ed25519
```

## Integrate

```python
from isis_report_lib import Report

report = Report(payload)
report.export_xlsx({"excel_table": True})
```

```yaml
- uses: thepaneb/isis-report-lib/.github/actions/render@v1.7.0
  with:
    input: payload.json
    output: report.pdf
    format: pdf
```

```bash
docker run --rm -v "$PWD:/work" ghcr.io/thepaneb/isis-report-lib:1.7.0 generate payload.json -o report.pdf
```

## For agents

```bash
isis-report skill -o SKILL.md
isis-report mcp          # stdio MCP server (also: isis-report-mcp)
```

See [Agent skill](agent-skill.md) for what it covers, and the cookbook recipes
for a [CI validation gate](how-to/cookbook.md#ci-validation-gate) and a
[Factur-X hybrid invoice](how-to/cookbook.md#factur-x-hybrid-invoice).

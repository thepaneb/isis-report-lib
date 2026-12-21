# CLI recipes

```bash
isis-report generate order.toon -o report.pdf --page-format Letter
isis-report generate invoice.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
isis-report generate payload.json -o report.pdf --attach data.csv --pdf-a 3b --keywords "sales,2026"
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible
isis-report generate table.md -o report.pdf
isis-report generate ledger.xlsx --sheet Orders -o report.pdf   # needs the xlsx extra
isis-report generate orders.parquet -o report.pdf               # needs the arrow extra
isis-report generate orders.xml -o report.pdf
isis-report generate ledger.dat --input-format xlsx --sheet Orders -o report.pdf
isis-report validate ledger.xlsx --sheet Orders --json
isis-report diff orders.xml other.xml --format csv
isis-report generate data.csv --delimiter ";" -o report.xlsx
isis-report generate payload.json --format csv --bom -o report.csv
isis-report generate payload.json -o report.xlsx --excel-table --totals-formula --merge-title --native-sparklines
isis-report generate payload.json --format text -o report.txt
isis-report render payload.json --format text -o report.txt
isis-report render order.toon --inline-css -o email.html   # needs the email extra
isis-report schema -o payload.schema.json                 # JSON Schema for editors
isis-report structure report.pdf --json                    # PDF structure tree (roles/alt/MCIDs)
isis-report validate payload.json --json                # checked/problems plus consolidated payload reports
isis-report validate payload.json --template-dir templates --template-name report.jinja --max-rows 10000 --json
isis-report init sales --from sales.csv --sample-rows 10   # infer payload from CSV/Parquet/Excel/JSON/JSONL/Markdown/XML
isis-report init orders --from orders.xml
isis-report init events --from events.jsonl
isis-report chart chart.json -o chart.svg                 # chart spec -> standalone SVG
isis-report qr "https://example.com/order/42" --error h -o qr.svg   # QR SVG (needs the barcode extra)
isis-report diff a.json b.json --format csv              # unified diff (exit 0/1)
isis-report lint templates/report.jinja --input payload.json  # unknown template variables
isis-report generate reports/ -o out/ --format csv --quiet     # no status output (errors stay on stderr)
isis-report generate reports/ -o out/ --format csv --verbose   # progress and timing on stderr
isis-report generate reports/ -o out/ --format csv --json      # one JSON event per file (NDJSON)
```

XLSX workbooks and DOCX documents carry `meta.title`, `sub_title` (subject),
`company` (author), `source_note` (description) and `locale` (language) as
Office document properties (empty values are omitted).

Exit codes: `0` ok, `1` generation failure, `2` bad input/usage. Key files
should be `0600` (the CLI warns otherwise on POSIX; `--require-key-permissions`
makes it fail).

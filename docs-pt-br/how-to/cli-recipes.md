# Receitas de CLI

```bash
isis-report generate order.toon -o report.pdf --page-format Letter
isis-report generate invoice.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
isis-report generate payload.json -o report.pdf --attach data.csv --pdf-a 3b --keywords "sales,2026"
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible
isis-report generate table.md -o report.pdf
isis-report generate ledger.xlsx --sheet Orders -o report.pdf   # precisa do extra xlsx
isis-report generate orders.parquet -o report.pdf               # precisa do extra arrow
isis-report generate orders.xml -o report.pdf
isis-report generate ledger.dat --input-format xlsx --sheet Orders -o report.pdf
isis-report validate ledger.xlsx --sheet Orders --json
isis-report diff orders.xml other.xml --format csv
isis-report generate data.csv --delimiter ";" -o report.xlsx
isis-report generate payload.json --format csv --bom -o report.csv
isis-report generate payload.json -o report.xlsx --excel-table --totals-formula --merge-title --native-sparklines
isis-report generate payload.json --format text -o report.txt
isis-report render payload.json --format text -o report.txt
isis-report render order.toon --inline-css -o email.html   # precisa do extra email
isis-report schema -o payload.schema.json                 # JSON Schema para editores
isis-report structure report.pdf --json                    # árvore de estrutura do PDF (roles/alt/MCIDs)
isis-report validate payload.json --json                # checked/problems mais relatórios consolidados
isis-report validate payload.json --template-dir templates --template-name report.jinja --max-rows 10000 --json
isis-report init sales --from sales.csv --sample-rows 10   # infere payload de CSV/Parquet/Excel/JSON/JSONL/Markdown/XML
isis-report init orders --from orders.xml
isis-report init events --from events.jsonl
isis-report chart chart.json -o chart.svg                 # spec de gráfico -> SVG standalone
isis-report qr "https://example.com/order/42" --error h -o qr.svg   # QR SVG (precisa do extra barcode)
isis-report diff a.json b.json --format csv              # diff unificado (exit 0/1)
isis-report lint templates/report.jinja --input payload.json  # variáveis desconhecidas
isis-report generate reports/ -o out/ --format csv --quiet     # sem saída de status (erros continuam em stderr)
isis-report generate reports/ -o out/ --format csv --verbose   # progresso e tempo em stderr
isis-report generate reports/ -o out/ --format csv --json      # um evento JSON por arquivo (NDJSON)
```

Pastas XLSX e documentos DOCX carregam `meta.title`, `sub_title` (subject),
`company` (author), `source_note` (description) e `locale` (language) como
propriedades do documento Office (valores vazios são omitidos).

Códigos de saída: `0` ok, `1` falha de geração, `2` entrada/uso inválido.
Arquivos de chave devem ser `0600` (o CLI avisa caso contrário no POSIX;
`--require-key-permissions` faz falhar).

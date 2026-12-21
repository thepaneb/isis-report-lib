# Toolbox

Todas as superfícies executáveis do projeto numa página. O índice legível por
máquina é o [`toolbox.json`](https://github.com/thepaneb/isis-report-lib/blob/main/docs/toolbox.json) (mantido em sincronia com o CLI por um
teste).

## Começar um projeto

```bash
isis-report init my-report
isis-report init sales --from sales.csv --sample-rows 10   # infere payload de CSV/Parquet/Excel/JSON/JSONL/Markdown/XML
cd my-report
isis-report serve payload.json --open --watch
```

## Gerar

```bash
isis-report generate payload.json -o report.pdf
isis-report generate payload.json -o invoice.pdf --factur-x factur-x.xml --factur-x-level en16931
isis-report generate payload.json -o archive.pdf --pdf-a 2b --author ACME --reproducible
isis-report generate payload.json -o report.pdf --attach data.csv --pdf-a 3b --keywords "sales,2026"
PDF_PASSWORD=... isis-report generate payload.json -o locked.pdf --user-password-env PDF_PASSWORD --permissions print,copy
isis-report generate payload.json -o report.docx --reproducible
isis-report generate table.md -o report.pdf
isis-report generate ledger.xlsx --sheet Orders -o report.pdf   # precisa do extra xlsx
isis-report generate orders.parquet -o report.pdf               # precisa do extra arrow
isis-report generate orders.xml -o report.pdf
isis-report generate ledger.dat --input-format xlsx --sheet Orders -o report.pdf
isis-report generate payload.json -o report.xlsx
isis-report generate payload.json -o report.html --interactive
isis-report generate payload.json -o report.md
isis-report generate payload.json --format jsonl -o report.jsonl
isis-report render payload.json -o report.html --interactive
isis-report render payload.json --format text
```

## Explorar e inspecionar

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
isis-report qr "https://example.com/order/42" --error h -o qr.svg   # precisa do extra [barcode]
isis-report completions bash -o isis-report.bash   # completições de shell (bash/zsh/fish/powershell/elvish)
isis-report man -o isis-report.1                       # página de manual roff (--format text para texto puro)
```

## Migrar

```bash
isis-report migrate jrxml legacy.jrxml -o payload.json
python scripts/compare_migration_pdfs.py old.pdf new.pdf --out .jev/migration
```

Leia um relatório JRXML para um payload inicial mais um inventário de trabalho
manual (`--json` para `{payload, inventory}`), ou compare um PDF legado com a
nova saída (páginas, similaridade de texto e similaridade de pixels/imagens
opcional). Veja os guias de [Hub de migração](migration.md) para todos os guias (JasperReports,
bibliotecas Python, Styler/Great Tables e Rust).

## Assinar

```bash
isis-report keygen --kind ed25519 -o private.pem --public-out public.pem
isis-report sign report.pdf --key-file private.pem --alg ed25519 -o report.signed.pdf
isis-report verify report.signed.pdf --key-file public.pem --alg ed25519
```

## Integrar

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

## Para agentes

```bash
isis-report skill -o SKILL.md
isis-report mcp          # stdio MCP server (also: isis-report-mcp)
```

Veja [Skill de agente](agent-skill.md) para o que ela cobre, e as receitas do
livro para um
[gate de validação em CI](how-to/cookbook.md#ci-validation-gate) e uma
[nota híbrida Factur-X](how-to/cookbook.md#factur-x-hybrid-invoice).

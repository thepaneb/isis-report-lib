# Carregando dados

Payloads também vêm de texto `.toon`, CSV, JSON, tabelas Markdown, dataframes e SQL — todo builder
devolve o mesmo dict de payload, então tudo abaixo vale igualmente:

```python
from isis_report_lib import generate_pdf_from_toon, render_html_from_toon
from isis_report_lib.inputs import from_arrow, from_csv, from_dataframe, from_dbapi, from_duckdb, from_json, from_jsonl, from_polars

generate_pdf_from_toon(open("order.toon", encoding="utf-8").read())
generate_pdf(from_csv("sales.csv", delimiter=";"))   # coerção leve de int/float/bool
generate_pdf(from_json("payload.json"))              # lista -> data; payload completo passa direto
generate_pdf(from_jsonl("data.jsonl"))               # objetos JSON delimitados por linha
generate_pdf(from_excel("sales.xlsx", sheet="Sheet1"))  # primeira linha como cabeçalho; extra xlsx
generate_pdf(from_parquet("data.parquet"))           # precisa do extra arrow
generate_pdf(from_markdown("table.md"))               # primeira tabela Markdown do documento
generate_pdf(from_rows([(1, "Pen"), (2, "Book")], columns=["qty", "name"]))  # linhas + nomes de coluna
generate_pdf(from_xml("report.xml"))                  # um registro por filho do elemento raiz
generate_pdf(from_dataframe(df, meta={"title": "Sales"}))  # precisa do extra pandas
generate_pdf(from_polars(pl_df, meta={"title": "Sales"}))  # precisa do extra polars
generate_pdf(from_arrow(table, meta={"title": "Sales"}))   # precisa do extra arrow
generate_pdf(from_duckdb(conn, "SELECT * FROM sales"))     # precisa do extra duckdb
generate_pdf(from_dbapi(db_conn, "SELECT * FROM sales"))   # qualquer driver DB-API
```

O CLI aceita as mesmas entradas de payload: `.json`, `.jsonl`, `.toon`, `.csv`,
`.xlsx`/`.xlsm` (com `--sheet`), `.parquet`, `.xml` e tabelas Markdown
(`.md`/`.markdown` ou `--input-format markdown`, primeira tabela GFM), com
`--input-format` para sobrescrever a detecção por extensão em `generate`,
`render`, `serve`, `diff` e `validate`. O `generate` em lote e o `validate` de
diretório descobrem todos eles (o `validate` ignora documentos Markdown sem
tabela); Excel precisa de `[xlsx]`, Parquet precisa de `[arrow]`, e XML mantém
a rejeição de DOCTYPE/entidade e o limite de bytes. Extras opcionais ausentes
saem com código 2 e a dica de instalação; o `validate` também aceita `--sheet`,
`--input-format` e `--delimiter`.

Para criar um projeto a partir de um arquivo de dados real em vez do payload de
exemplo, `isis-report init sales --from data.csv` (ou `.parquet`/`.xlsx`/`.xlsm`,
linhas brutas `.json`, `.jsonl`, tabelas `.md`/`.markdown` ou filhos da raiz
`.xml`, com `--sheet` para Excel, `--delimiter` para CSV e `--sample-rows`)
infere `payload.json` com um layout plano (rótulos, máscaras e alinhamento),
linhas de amostra e uma nota no README; listas/objetos de linha JSON são
aceitos enquanto um payload de relatório completo é rejeitado com dica para usá-lo
diretamente, XML mantém a rejeição de DOCTYPE/entidade e o limite de bytes, e
Parquet/Excel usam os extras opcionais `[arrow]`/`[xlsx]`.

`.toon` é o formato compacto de autoria (`data[n]` guarda os registros):

```toon
meta:
  title: Sales Order
  mode: exact
layout:
  product{Product,str,left}
  total{Total,float,right,sum}
data[1]:
  - product: Pen
    total: 5.50
```

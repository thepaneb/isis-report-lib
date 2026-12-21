# Loading data

Payloads also come from `.toon` text, CSV, JSON, Markdown tables, dataframes and SQL — every
builder returns the same payload dict, so everything below applies equally:

```python
from isis_report_lib import generate_pdf_from_toon, render_html_from_toon
from isis_report_lib.inputs import from_arrow, from_csv, from_dataframe, from_dbapi, from_duckdb, from_json, from_jsonl, from_polars

generate_pdf_from_toon(open("order.toon", encoding="utf-8").read())
generate_pdf(from_csv("sales.csv", delimiter=";"))   # light int/float/bool coercion
generate_pdf(from_json("payload.json"))              # list -> data; full payload passes through
generate_pdf(from_jsonl("data.jsonl"))               # newline-delimited JSON objects
generate_pdf(from_excel("sales.xlsx", sheet="Sheet1"))  # first row as header; needs the xlsx extra
generate_pdf(from_parquet("data.parquet"))           # needs the arrow extra
generate_pdf(from_markdown("table.md"))               # first Markdown table in the document
generate_pdf(from_rows([(1, "Pen"), (2, "Book")], columns=["qty", "name"]))  # rows + column names
generate_pdf(from_xml("report.xml"))                  # one record per child of the root element
generate_pdf(from_dataframe(df, meta={"title": "Sales"}))  # needs the pandas extra
generate_pdf(from_polars(pl_df, meta={"title": "Sales"}))  # needs the polars extra
generate_pdf(from_arrow(table, meta={"title": "Sales"}))   # needs the arrow extra
generate_pdf(from_duckdb(conn, "SELECT * FROM sales"))     # needs the duckdb extra
generate_pdf(from_dbapi(db_conn, "SELECT * FROM sales"))   # any DB-API driver
```

The CLI accepts the same payload inputs: `.json`, `.jsonl`, `.toon`, `.csv`,
`.xlsx`/`.xlsm` (with `--sheet`), `.parquet`, `.xml` and Markdown tables
(`.md`/`.markdown` or `--input-format markdown`, first GFM table), with
`--input-format` to override extension detection for `generate`, `render`,
`serve`, `diff` and `validate`. Batch `generate` and directory `validate`
discover all of them (the latter skips Markdown documents without a table);
Excel needs `[xlsx]`, Parquet needs `[arrow]`, and XML keeps its
DOCTYPE/entity rejection and byte cap. Missing optional extras exit 2 with the
install hint; `validate` also accepts `--sheet`, `--input-format` and
`--delimiter`.

To scaffold a project from a real data file instead of the example payload,
`isis-report init sales --from data.csv` (or `.parquet`/`.xlsx`/`.xlsm`, raw
`.json` rows, `.jsonl`, `.md`/`.markdown` tables or `.xml` root children, with
`--sheet` for Excel, `--delimiter` for CSV and `--sample-rows`) infers
`payload.json` with a flat layout (labels, masks and alignment), sample rows and
a README note; JSON row lists/objects are accepted while a full report payload
is rejected with a hint to use it directly, XML keeps DOCTYPE/entity rejection
and the byte cap, and Parquet/Excel use the optional `[arrow]`/`[xlsx]` extras.

`.toon` is the compact authoring format (`data[n]` holds the records):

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

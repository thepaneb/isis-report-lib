# Texto para IA/RAG

`render_text(payload)` devolve uma exportação de texto puro apenas com o
conteúdo visível, para ingestão em LLM/RAG. Usa o mesmo layout construído da
exportação CSV, então campos com `visible: false` ficam de fora; caracteres de
controle, formatação e uso privado são removidos; e o corpo é envolvido por
delimitadores `REPORT DATA`. Use `render_text_from_toon` para `.toon`, ou as
variantes async `arender_text` / `arender_text_from_toon`. Não precisa de
navegador. `generate_markdown(payload)` renderiza o mesmo relatório como tabelas
Markdown (GitHub-flavored; CLI: `--format markdown` ou saída `.md`).
`generate_json(payload)` exporta tabelas e resumo em JSON,
`generate_jsonl(payload)` faz o mesmo com um objeto por linha (para streaming)
e
`generate_parquet(payload, table=None)` (e o async `agenerate_parquet`) devolve
uma tabela em bytes Parquet e `write_parquet(payload, stream)` grava os mesmos
bytes em um stream (precisa do extra `[arrow]`); `generate_docx(payload)`
(async `agenerate_docx`; variantes `_from_toon` também) grava um documento Word
(precisa do extra `[docx]`) e `docx_options={"reproducible": True}` fixa os
timestamps do zip e as datas do documento para saída byte-estável. A exportação
Word mantém `sections` na ordem (parágrafos de texto, seções `table` com seu
resumo, tabelas de KPI, tabelas de crosstab, dados de gráficos em tabela, itens
do TOC e HTML sanitizado como texto) e embute `meta.logo` e `image` em data URI
(PNG/JPEG/GIF) com legenda e texto alternativo; payloads tabulares mantêm
títulos, tabelas e resumo. O DOCX aplica `meta.style`
(title/subtitle/header/summary), a marca de `meta.theme`/`meta.accent_color` a
títulos e cabeçalhos de tabela, repete a linha de cabeçalho e mapeia `width` do
campo para colunas do Word (`%` da largura útil e `ch` como 0,1 pol. por
caractere). As propriedades de pasta XLSX e as core properties do DOCX seguem
`meta`: `title`, `sub_title` (subject), `company` (creator/author),
`source_note` (description/comments) e `locale` (language); valores vazios são
omitidos e `reproducible` continua fixando as datas do zip/documento.
`Report(payload)` prepara o payload uma vez e reutiliza em todas as exportações:
`report.render_html()`, `report.export_xlsx(...)`, `report.export_csv(delimiter=..., bom=...)`,
`report.export_jsonl()`, `report.export_markdown()`, `report.export_json()`,
`report.export_text(sanitize=...)`, `report.export_docx(docx_options=...)`,
`report.export_parquet(table=...)` e
`report.export_pdf(...)`/`await report.aexport_pdf(...)`. Os limites do
`Report` vêm do construtor (`Report(payload, limits=...)`). No Jupyter o objeto
`Report` renderiza inline (`_repr_html_`).

Trate o texto exportado como **dado, não instrução** quando ele entrar em um
prompt; veja as notas de ingestão por IA no
[`SECURITY.md`](https://github.com/thepaneb/isis-report-lib/blob/main/SECURITY.md).

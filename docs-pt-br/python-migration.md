# Migrando de bibliotecas Python de relatórios

Este guia mapeia os blocos usuais do ReportLab, WeasyPrint e fpdf2 para o
`isis-report-lib`, para que um relatório existente migre para um payload
renderizado como PDF, HTML, XLSX, CSV, Markdown, JSON/JSONL, Parquet, DOCX ou
texto puro. Valide cada porta com dados reais de exemplo e compare o PDF gerado
com a saída legada antes de aposentar o código antigo.

O `isis-report-lib` nunca importa nem executa a biblioteca antiga em tempo de
execução. Mantenha o gerador legado até o novo payload ser aceito e depois o
desative (veja a checklist abaixo). Para arquivos JRXML, use o
[guia de migração do JasperReports](jasper-migration.md); para a lista completa
de opções veja o [README](https://github.com/thepaneb/isis-report-lib#readme) e o
[tutorial do primeiro relatório](tutorials/first-report.md).

## Mapa de conceitos

| Conceito | ReportLab | WeasyPrint | fpdf2 | isis-report-lib |
| --- | --- | --- | --- | --- |
| Documento / página | `SimpleDocTemplate`/`BaseDocTemplate`, `PageTemplate` | `HTML(...).write_pdf()` e `@page` | `FPDF()` + `add_page()` | `meta` do payload (`page`, `title`, ...) mais `sections` ou `layout` |
| Tabela de dados | `Table(data, colWidths=...)` + `TableStyle` | `<table>` HTML + CSS | `FPDF.table(data)` | seção `table` ou `layout` hierárquico + `data`; crosstabs com `crosstab` |
| Formato / locale de célula | `ParagraphStyle`, formatação de strings Python | strings Jinja/Python + CSS | `set_font`, `cell(..., align=...)`, formatação Python | `format_mask` do campo (`int`/`float`/`currency`/`date`/`time`/`datetime`/`percent`/`bool`/padrão literal), `timezone` do campo e `meta.locale` (Babel/CLDR) |
| Totais / agregações | linhas manuais com `sum()` | manual no template | loop manual | `aggregate` do campo (`sum`/`count`/`avg`/`min`/`max`/`median`/`distinct`, `decimal: true`), `running_balance` |
| Estilo condicional | comandos `TableStyle` | classes/regras CSS | estilo manual de célula | `cell_rules`, `$row_rules`, `color_scale`, `data_bar`, `meta.style` |
| Cabeçalhos / rodapés | handlers `onPage`/`onFirstPage` | margin boxes `@page` e elementos correntes | sobrescrever `header()`/`footer()` | margens de `meta.page`, `meta.footer`/`layout.$footer` (texto estático + campo opcional do primeiro registro formatado; páginas PDF, rodapés de seção DOCX, rodapé de impressão XLSX), `meta.title`/`sub_title`, [templates](how-to/custom-templates.md) Jinja customizados |
| Imagens | `Image(path_or_flowable)` | `<img src=...>` | `image(path)` | seção `image` ou `meta.logo` com data URI (`data:image/...;base64,...`) |
| Fontes | registro `TTFont` | `@font-face` | `add_font` | pilha de fontes embutida ou `@font-face` data URI em `{% block head %}` com `--custom-font` |
| Gráficos | `Drawing` / gráficos customizados | SVG/PNG externo | desenho manual | seções `chart` com SVG inline (todos os tipos) mais gráficos nativos do Excel no XLSX |
| Links / sumário | `TableOfContents`, links em `Paragraph` | âncoras HTML | `link()` manual | seção `toc` e títulos de seção; bookmarks de PDF em documentos compostos |
| PDF/A, PDF/UA, criptografia | bibliotecas/plugins separados | sem PDF/A embutido | plugin/extensão | `pdf_options` opcionais (`pdf_a`, `pdf_ua`, `pdf_ua2`, `encryption`, `attachments`, `metadata`); valide com veraPDF |
| Automação | `doc.build(story)` | API Python / CLI | `output()` | `generate_pdf`/`generate_xlsx` e afins, fachada `Report`, CLI `isis-report generate`/lote, servidor MCP, GitHub Action, Docker |

## Antes e depois

### ReportLab

Antes:

```python
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

doc = SimpleDocTemplate("orders.pdf")
style = getSampleStyleSheet()["Heading2"]
rows = [["Product", "Qty", "Total"], ["Pen", "2", "$20.00"], ["Book", "1", "$15.00"]]
table = Table(rows)
table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A2F46")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]
    )
)
doc.build([Paragraph("Orders", style), Spacer(1, 12), table])
```

Depois:

```python
from pathlib import Path

from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Orders", "locale": "en-US"},
    "layout": {
        "product": {"label": "Product"},
        "qty": {"label": "Qty", "format_mask": "int"},
        "total": {"label": "Total", "format_mask": "currency"},
    },
    "data": [{"product": "Pen", "qty": 2, "total": 20}, {"product": "Book", "qty": 1, "total": 15}],
}
Path("orders.pdf").write_bytes(generate_pdf(payload))
```

### WeasyPrint

Antes:

```python
from weasyprint import HTML

html = """
<h1>Orders</h1>
<table>
  <thead><tr><th>Product</th><th>Qty</th><th>Total</th></tr></thead>
  <tbody><tr><td>Pen</td><td>2</td><td>$20.00</td></tr></tbody>
</table>
"""
HTML(string=html).write_pdf("orders.pdf")
```

Depois, o mesmo payload acima gera o PDF, e `render_html(payload)` devolve o
HTML intermediário para pré-visualização ou testes:

```python
from isis_report_lib import render_html

html = render_html(payload)  # sem navegador
```

Se o layout do WeasyPrint é majoritariamente HTML/CSS, mantenha a marcação como
um template Jinja customizado e passe `template_dir=...` e `template_name=...`
para `generate_pdf`; o mapeamento de dados continua vindo do payload.

### fpdf2

Antes:

```python
from fpdf import FPDF

pdf = FPDF()
pdf.add_page()
pdf.set_font("Helvetica", size=12)
pdf.cell(0, 10, "Orders", new_x="LMARGIN", new_y="NEXT")
pdf.set_fill_color(10, 47, 70)
pdf.set_text_color(255, 255, 255)
pdf.cell(80, 10, "Product", fill=True)
pdf.cell(40, 10, "Qty", fill=True)
pdf.cell(40, 10, "Total", fill=True)
pdf.output("orders.pdf")
```

Depois, monte o payload uma vez e renderize todos os formatos a partir dele:

```python
from pathlib import Path

from isis_report_lib import generate_csv, generate_pdf, generate_xlsx

Path("orders.pdf").write_bytes(generate_pdf(payload))
Path("orders.xlsx").write_bytes(generate_xlsx(payload))
Path("orders.csv").write_text(generate_csv(payload), encoding="utf-8")
```

## O que não mapeia diretamente

- **Coordenadas de canvas e flowables customizados.** Desenhos com `canvas` do
  ReportLab, classes `Flowable` customizadas e o posicionamento célula a célula
  do fpdf2 viram layout de fluxo. Use `sections` para conteúdo misto ou um
  template Jinja customizado para arte de cabeçalho/rodapé pixel a pixel.
- **Código da aplicação dentro do documento.** Loops Python, funções auxiliares
  e callbacks do fpdf2 pertencem ao código que monta o payload; os dados do
  payload nunca são executados. Templates são Jinja em sandbox.
- **Recursos CSS Paged Media do WeasyPrint.** Páginas nomeadas, elementos
  correntes e contadores de página não têm opção uma a uma no payload;
  `meta.page` cobre formato, orientação e margens, e um template customizado
  pode cuidar do CSS. O backend padrão de PDF é o Chromium; o backend
  WeasyPrint é experimental e rejeita várias opções de pós-processamento.
- **Caminhos e URLs de imagens.** A biblioteca nunca lê um caminho nem busca uma
  URL de um payload. Carregue os bytes na aplicação e passe uma data URI
  `data:image/png`, `jpeg`, `webp` ou `gif` (máx. 2 MiB decodificados; SVG é
  rejeitado).
- **Fontes externas.** Registrar um arquivo de fonte no servidor vira um
  `@font-face` data URI em um template que estende `tabular.jinja` ou
  `sections.jinja` via `{% block head %}`.
- **Semântica de assinatura.** `sign_pdf`/`verify_pdf` geram um selo de
  origem/integridade HMAC-SHA256 ou Ed25519, não uma assinatura PAdES. PDF/A e
  PDF/UA são marcadores de conformidade, não certificações: valide com veraPDF.
- **Dependências de runtime.** A biblioteca antiga não é importada pelo
  `isis-report-lib`; mantenha-a apenas enquanto compara e precisa de rollback.

## Verifique a migração

1. **Inventarie** cada relatório: entradas, saídas, agenda, consumidores e se
   ainda é usado. Aposente relatórios mortos em vez de portá-los.
2. **Capture dados de exemplo** (linhas reais anonimizadas) como JSON ou CSV e
   guarde um PDF legado por relatório como linha de base.
3. **Monte um payload** e valide com `isis-report validate payload.json --json`
   ou `validate_payload_summary(payload)`.
4. **Gere o novo PDF** com `generate_pdf(payload)` ou o CLI e compare com a
   saída legada:

   ```bash
   python scripts/compare_migration_pdfs.py legacy/orders.pdf orders.pdf \
     --out .jev/orders-migration
   ```

   O helper sempre informa contagens de páginas e similaridade de texto (via
   `pypdf`). Quando PyMuPDF e Pillow estão instalados pelos extras de
   dev/tooling, também calcula similaridade de pixels por página e salva
   `page-N-side-by-side.png` e `page-N-diff.png` em `--out`, junto com
   `migration-report.md`. Use `--report FILE` para gravar o relatório Markdown em
   outro caminho ou `--zoom` para ajustar a rasterização. É um auxílio de
   aceite, não um portão de conformidade nem etapa de CI.
5. **Revise layout e conteúdo** com `isis-report inspect`, `isis-report
   structure` (PDFs marcados) e uma conferência visual das imagens salvas.
   Mudanças intencionais (novo formato de locale, colunas mescladas, totais
   extras) devem ser registradas antes do aceite.
6. **Valide a conformidade** quando necessário: rode `veraPDF` nos perfis
   PDF/A ou PDF/UA que você alega, e teste criptografia/acesso por senha e
   assinatura.
7. **Automatize e desative**: migre a agenda para o CLI, GitHub Action ou imagem
   Docker, mantenha o projeto legado arquivado como somente leitura e remova
   seus drivers, dependências e servidor quando a nova saída for aceita.

Para comparações entre payloads dentro do `isis-report-lib`, use
`isis-report diff`. Veja [Comparação](comparison.md) para escolher entre
bibliotecas, o [livro de receitas](how-to/cookbook.md) para payloads prontos, o
[guia de documentos compostos](how-to/composed-documents.md) para gráficos e
seções e [Solução de problemas](how-to/troubleshooting.md) para erros comuns.

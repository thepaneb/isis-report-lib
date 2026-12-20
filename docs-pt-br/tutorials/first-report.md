# Primeiro relatório

Instale o extra de PDF e uma build do Chromium:

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium
```

Um relatório é um dict de payload: `meta` (título e afins), um `layout`
opcional (colunas) e `data` (registros):

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Sales Order", "locale": "en-US"},
    "layout": {
        "product": {"label": "Product", "format_mask": "str", "alignment": "left"},
        "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
    },
    "data": [{"product": "Pen", "total": 5.50}, {"product": "Ink", "total": 12.00}],
}

pdf_bytes = generate_pdf(payload)
open("report.pdf", "wb").write(pdf_bytes)
```

Async e HTML sem navegador:

```python
from isis_report_lib import agenerate_pdf, render_html

pdf_bytes = await agenerate_pdf(payload)  # pool de navegador compartilhado
html = render_html(payload)               # não precisa de navegador
```

# First report

Install the PDF extra and a Chromium build:

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium
```

A report is a payload dict: `meta` (title and friends), an optional
`layout` (columns), and `data` (records):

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

Async and HTML without a browser:

```python
from isis_report_lib import agenerate_pdf, render_html

pdf_bytes = await agenerate_pdf(payload)  # shared browser pool
html = render_html(payload)               # no browser needed
```

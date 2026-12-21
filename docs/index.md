# isis-report-lib

Tabular PDF reports from Python — hierarchical layouts, Jinja2 rendering, Playwright PDF. One function call from data to a print-ready document: sync or async, from a Python dict or a compact `.toon` file.

[PyPI](https://pypi.org/project/isis-report-lib/) · [Source](https://github.com/thepaneb/isis-report-lib) · [Releases](https://github.com/thepaneb/isis-report-lib/releases) · [Wiki](https://github.com/thepaneb/isis-report-lib/wiki)

[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17047/badge)](https://www.bestpractices.dev/projects/17047)

**[See real outputs](gallery.md)** — PDF, HTML, XLSX and CSV generated from the
examples. **[How it compares](comparison.md)** — a fair look at WeasyPrint,
ReportLab and fpdf2.

## What it does

From nested records to a polished PDF. The document adapts to the data instead of rigid bands.

- **Hierarchical layouts** — nested groups become sections; flat child lists render as tables.
- **JSON, JSONL, CSV or `.toon`** — pass a dict/`ReportPayload`, a compact indented `.toon`, JSON Lines, CSV, a DataFrame/Arrow table, a DuckDB query or any DB-API cursor.
- **Jinja2 templates** — bundled in the package; point `template_dir` at your own directory to override the layout or reuse its macros.
- **Images, watermark and TOC** — data-URI images, optional logo/watermark and linked contents; PDFs also get bookmarks from the headings.
- **Four document outputs + text** — PDF, XLSX (with native charts), CSV and HTML from the same payload; `render_text` adds a sanitized plain-text export for LLM/RAG.
- **Optional Playwright PDF** — with the `[pdf]` extra, Chromium renders the final document. Sync API opens/closes the browser per call; async API reuses a shared pool.
- **Sync and async** — `generate_pdf`, `agenerate_pdf` and `render_html` for the intermediate HTML (no browser needed).
- **Locale-aware masks** — `str`, `int`, `float`, `date`, `time`, `datetime`, `percent`, `currency` and `bool` via Babel/CLDR, with optional field `timezone`.

## Quickstart

```bash
pip install "isis-report-lib[pdf]"
playwright install chromium   # required to generate PDFs
```

> After upgrading `playwright`, reinstall the browser: each Playwright version pins a specific Chromium build.

HTML, CSV and text exports do not need Playwright; install the base package for those. XLSX uses the `[xlsx]` extra and also needs no browser.

```python
from isis_report_lib import generate_pdf

payload = {
    "meta": {"title": "Sales Order", "sub_title": "2024", "mode": "exact"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
        },
    },
    "data": [{"company": "ACME", "orders": [{"order": 750, "total": 4000}]}],
}

pdf_bytes = generate_pdf(payload)
open("report.pdf", "wb").write(pdf_bytes)
```

Async, intermediate HTML (no browser) and CLI:

```python
from isis_report_lib import agenerate_pdf, render_html

pdf_bytes = await agenerate_pdf(payload)
html = render_html(payload)
```

```bash
isis-report generate examples/sales_order.toon -o report.pdf
isis-report render examples/sales_order.toon -o report.html
```

## Payload at a glance

Declarative behavior, not rigid templates. See the full parameter table in the project README.

| Field | What it controls |
|---|---|
| `meta` | Title, subtitle, mode, locale, currency, accent color, page size/orientation, quotas (`max_rows`, `max_bytes`), `printed_at` (auto-filled) and per-page PDF `footer` text/field. |
| `layout` | Hierarchical field definitions — labels, masks, alignment, visibility. Omit to infer from the data. |
| `data` | Raw records or the template format with nested groups. |
| `aggregate` | `sum`, `count`, `avg`, `min`, `max`, `median`, `distinct` — group footers, detail footers and grand summaries. |
| `$print_when` | Keep only rows matching a field condition. |
| `$order_by` | Sort rows by one or more fields, with nulls last. |
| `visible` / `visible_when` | Hide a column, conditionally. |

## Documentation map

The documentation follows [Diátaxis](https://diataxis.fr/), so every page has
one job:

| Mode | Start here | What it is |
|---|---|---|
| Tutorials | [First report](tutorials/first-report.md) | Learning-oriented lessons that walk you from zero to a generated report. |
| How-to guides | [How-to guides](guide.md) | Task-oriented recipes for data loading, PDF features, signing, hardening and operations. |
| Reference | [API reference](api.md), [Toolbox](toolbox.md) | Information lookups: public signatures, commands and policies. |
| Explanation | [Explanation](explanation/index.md) | Understanding-oriented background: comparisons, design and threat model. |

## Going further

- **How-to guides** — task-oriented walkthroughs: data inputs, sections, signing, hardening, CLI recipes, troubleshooting.
- **Demo** — a runnable board pack in [`demo/`](https://github.com/thepaneb/isis-report-lib/tree/main/demo) (one payload, four outputs).
- **Gallery** — real PDF/HTML/XLSX/CSV outputs, with the source payload.
- **Comparison** — when to choose this library, WeasyPrint, ReportLab or fpdf2.
- **API reference** — generated signatures and docstrings for the public surface.
- **Standards** — architecture, engineering, security and design rules for contributors.
- **Security model (ASVS)** — OWASP ASVS 4.0.3 applicability mapping.
- **Contributing** — how to report bugs, propose changes and run the checks.
- **Roadmap** — what comes next, done log and non-goals.
- **Changelog** and **Security policy** live with the source on GitHub.

!!! note "Templates are code"
    Report *data* is escaped and never executed as template code — it is interpolated only. Custom templates (`.jinja` files, `template_dir`) execute: only load them from sources you trust.

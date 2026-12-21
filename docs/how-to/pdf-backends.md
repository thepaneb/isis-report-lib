# PDF backends

Chromium is the default. The experimental WeasyPrint backend needs the
`[weasyprint]` extra (plus GTK/Pango on Windows/macOS) and is selected
explicitly:

```python
generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
```

Set `ISIS_REPORT_PDF_BACKEND=weasyprint` for an environment fallback. WeasyPrint
supports `format`, `landscape`, `margin`, `width`/`height`, `tagged` (WeasyPrint
66+) and `outline` (bookmarks from the headings), renders the page footer
(optional `meta.footer` lines plus printed-at/page/powered-by logo) via CSS
margin boxes, blocks external URLs (data URIs only), and raises `ValueError` for
`page_ranges`, `scale`, `timeout`, header/footer templates, `debug_dir`,
`allowed_hosts`, Factur-X and right-to-left documents instead of ignoring them.

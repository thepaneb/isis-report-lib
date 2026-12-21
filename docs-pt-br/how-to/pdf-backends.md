# Backends de PDF

O Chromium é o padrão. O backend experimental WeasyPrint precisa do extra
`[weasyprint]` (e GTK/Pango no Windows/macOS) e é selecionado explicitamente:

```python
generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
```

Use `ISIS_REPORT_PDF_BACKEND=weasyprint` como fallback de ambiente. O WeasyPrint
suporta `format`, `landscape`, `margin`, `width`/`height`, `tagged` (WeasyPrint
66+) e `outline` (bookmarks a partir dos headings), renderiza o rodapé
(linhas opcionais de `meta.footer` mais impresso em/página/powered-by com logo)
via margin boxes CSS, bloqueia URLs externas (só data URIs) e levanta
`ValueError` para `page_ranges`, `scale`, `timeout`, templates de header/footer,
`debug_dir`, `allowed_hosts`, Factur-X e documentos right-to-left, em vez de
ignorá-los.

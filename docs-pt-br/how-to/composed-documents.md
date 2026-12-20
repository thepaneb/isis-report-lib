# Documentos compostos

Para relatórios livres, passe `sections` em vez de `data` + `layout`. Cada
entrada é uma de `table` (motor tabular completo), `text`, `kpi`, `chart`
(`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut` em SVG inline) ou `crosstab` (pivô com totais) ou `html` (sanitizado com allow-list de tags e
atributos, sem scripts ou referências de rede):

```python
payload = {
    "meta": {"title": "Board Pack", "locale": "en-US"},
    "sections": [
        {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
        {"type": "table", "title": "Sales", "layout": {...}, "data": [...]},
        {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42}]},
        {"type": "chart", "title": "Trend",
         "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
    ],
}
generate_pdf(payload)
```

Saldo corrente é só um campo com `"running_balance": "<source field>"` — somas
cumulativas na ordem das linhas (ex.: extratos bancários). O XLSX mantém os
dados de cada gráfico e adiciona um gráfico nativo do Excel
(`bar`/`line`/`area`/`pie`/`donut`); o CSV achata o gráfico em linhas label/value.

### Imagens, marca d'água e sumário

Imagens são dados do payload, nunca caminhos ou URLs: passe uma URI
`data:image/png|jpeg|webp|gif;base64,...` (máx. 2 MiB decodificados; SVG é
rejeitado). Use `meta.logo` para o ícone do cabeçalho, uma seção `image` para
figuras e `meta.watermark` para uma marca repetida na impressão:

```python
payload = {
    "meta": {
        "title": "Statement",
        "company": "ACME",
        "logo": "data:image/png;base64,...",
        "watermark": {"text": "DRAFT", "opacity": 0.08, "color": "#0A2F46", "angle": -35, "size": 110},
    },
    "sections": [
        {"type": "toc", "title": "Contents"},
        {"type": "image", "src": "data:image/png;base64,...",
         "alt": "Authorized signature", "width": 180, "align": "right"},
    ],
}
```

Uma seção `toc` linka todas as seções com título; PDFs também ganham bookmarks
a partir dos headings (`pdf_options={"outline": False}` desativa).

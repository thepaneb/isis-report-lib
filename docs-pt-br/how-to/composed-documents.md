# Documentos compostos

Para relatórios livres, passe `sections` em vez de `data` + `layout`. Cada
entrada é uma de `table` (motor tabular completo), `text`, `kpi`, `chart`
(`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut`/`treemap`/`funnel`/`bullet`/`boxplot`/`histogram` em SVG inline) ou `crosstab` (pivô com totais) ou `html` (sanitizado com allow-list de tags e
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
dados de cada gráfico e adiciona um gráfico nativo do Excel para os tipos
suportados (veja *Gráficos nativos do Excel* abaixo); o CSV achata o gráfico em
linhas label/value.

### Treemap, funnel e bullet

`treemap` distribui valores positivos em tiles squarified (com `colors`
opcional); `funnel` empilha estágios não negativos com total positivo como
trapézios centralizados; `bullet` desenha cada barra de medida (`values`) com
faixas qualitativas de fundo e marcador de alvo (`targets`, mesmo tamanho, não
negativos; `color` e `target_color` opcionais). Esses três tipos são apenas
SVG: CSV/XLSX achata `Label`/`Value` (mais coluna `Target` no `bullet`) e o
openpyxl não gera gráfico nativo.

```python
{"type": "chart", "title": "Funnel",
 "chart": {"kind": "funnel", "labels": ["Visit", "Signup", "Pay"], "values": [100, 50, 25]}}
{"type": "chart", "title": "Revenue vs target",
 "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]}}
```

### Box plots

`boxplot` (alias `box`) desenha uma caixa por grupo com linha de mediana, caixa
Q1/Q3, bigodes de 1.5 IQR e outliers. Passe uma série numérica plana em
`values` para uma caixa (nomeada por `labels[0]` ou `All`) ou uma lista de
grupos numéricos para uma caixa cada (com `labels` opcionais, padrão
`Group N`); `color` define caixa/bigodes e `outlier_color` os pontos de outlier.
CSV/XLSX achatam uma linha por caixa como `Label`, `Low`, `Q1`, `Median`, `Q3`,
`High`, `Outliers`; o gráfico continua apenas SVG (sem gráfico nativo no
Excel).

```python
{"type": "chart", "title": "Scores",
 "chart": {"kind": "boxplot", "labels": ["A", "B"],
           "values": [[1, 2, 3, 4, 100], [10, 12, 14]], "outlier_color": "#B03A3A"}}
```

### Histogramas

Gráficos `histogram` distribuem uma série numérica plana em `values` em
barras de frequência; `bins` usa `ceil(sqrt(n))` por padrão ou recebe um
inteiro positivo. O tooltip de cada barra mostra os limites e a contagem, e o
gráfico tem nome acessível com os totais de valores e bins. CSV/XLSX/DOCX
achatam uma linha por bin como `Bin` (texto do intervalo) e `Count`; o gráfico
continua apenas SVG (sem gráfico nativo no Excel).

```python
{"type": "chart", "title": "Scores",
 "chart": {"kind": "histogram", "values": [1, 2, 2, 3, 4], "bins": 2}}
```

### Scatter com coluna x numérica

Um gráfico `scatter` normalmente espaça os `labels` igualmente. Passe uma
lista `x` numérica junto com `values` para usar um eixo numérico de verdade: o
SVG posiciona os pontos proporcionalmente, CSV/XLSX mantêm colunas `X`/`Value` e
o XLSX gera um gráfico scatter nativo do Excel (`x` vira os x-values da série,
`values` os y-values). `labels` são nomes opcionais dos pontos; scatter só
com labels continua categórico (apenas SVG no XLSX).

```python
{"type": "chart", "title": "Risk vs return",
 "chart": {"kind": "scatter", "x": [1, 2, 3], "values": [10, 20, 15], "color": "#1B7A3D"}}
```

### Gráficos nativos do Excel

O XLSX adiciona um gráfico nativo do Excel para `bar` (vertical ou horizontal),
`line`, `area`, `stacked`, `radar`, `pie`, `donut` e `scatter` com `x` numérico.
Nos tipos com eixos (`bar`/`line`/`area`/`stacked`/`radar`/`scatter`),
`x_title` e `y_title` definem os títulos dos eixos (validados como strings);
`color` pinta o traço de `line`/`radar`/`scatter` (e os marcadores do scatter) e
o preenchimento sólido de `bar`/`area`/`stacked`. `width` e `height` são
inteiros positivos em pixels (o gráfico nativo converte para centímetros a
96 px/pol, padrão 600x300), `style` escolhe um estilo de gráfico do Excel (1-48)
e `legend: false` oculta a legenda. `gauge`, `heatmap`, `waterfall`, `treemap`,
`funnel`, `bullet`, `boxplot`, `histogram` e `scatter` só com labels continuam
apenas SVG (os dados ainda são achatados em CSV/XLSX).

```python
{"type": "chart", "title": "Trend",
 "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20],
           "color": "#1B7A3D", "x_title": "Month", "y_title": "Sales",
           "width": 640, "height": 320, "style": 42, "legend": False}}
```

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

### Tipos de seção customizados

Registre um tipo de seção em código (`register_section`) ou por um entry point
`isis_report_lib.sections`. O renderer recebe o dict bruto da seção e devolve
HTML; a saída sempre passa pelo sanitizador allow-list da seção `html`, então
scripts, event handlers, estilos e referências de rede são removidos. Escape
valores não confiáveis com `html.escape` para que continuem texto:

```python
from html import escape
from isis_report_lib import generate_pdf, register_section

def render_callout(section):
    text = escape(str(section.get("text", "")))
    return f"<div><strong>Note</strong><p>{text}</p></div>"

register_section("callout", render_callout)
payload = {
    "meta": {"title": "Board Pack", "locale": "pt-BR"},
    "sections": [{"type": "callout", "title": "Aviso", "text": "Revisar antes de publicar."}],
}
generate_pdf(payload)
```

Os nomes embutidos (`table`, `text`, `kpi`, `chart`, `crosstab`, `image`,
`toc`, `html`) não podem ser sobrescritos. Em CSV, XLSX, Markdown e texto uma
seção customizada é achatada em texto puro como a seção `html`.

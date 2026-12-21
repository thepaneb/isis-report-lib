# Composed documents

For free-form reports, pass `sections` instead of `data` + `layout`. Each
entry is one of `table` (full tabular engine), `text`, `kpi`, `chart`
(`bar`/`line`/`area`/`scatter`/`stacked`/`gauge`/`heatmap`/`radar`/`waterfall`/`pie`/`donut`/`treemap`/`funnel`/`bullet`/`boxplot`/`histogram` inline SVG) or
`crosstab` (pivot with totals) or `html` (sanitized with an allow-list of tags
and attributes, no scripts or network references):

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

A running balance is just a field with `"running_balance": "<source field>"` -
cumulative sums computed in row order (e.g. bank statements). XLSX keeps each
chart's data and adds a native Excel chart for the supported kinds (see
*Native Excel charts* below); CSV flattens the chart to label/value rows.

### Treemap, funnel and bullet

`treemap` lays positive values out as squarified tiles (optional `colors`);
`funnel` stacks non-negative stages with a positive total as centred
trapezoids; `bullet` draws each measure bar (`values`) with qualitative
background bands and a target marker (`targets`, same length, non-negative;
optional `color` and `target_color`). These three kinds are SVG-only: CSV/XLSX
flatten `Label`/`Value` (plus a `Target` column for `bullet`) and openpyxl
writes no native chart.

```python
{"type": "chart", "title": "Funnel",
 "chart": {"kind": "funnel", "labels": ["Visit", "Signup", "Pay"], "values": [100, 50, 25]}}
{"type": "chart", "title": "Revenue vs target",
 "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]}}
```

### Box plots

`boxplot` (alias `box`) draws a box per group with the median line, Q1/Q3 box,
1.5 IQR whiskers and outliers. Pass a flat numeric `values` series for one box
(named by `labels[0]` or `All`) or a list of numeric groups for one box each
(optional `labels`, default `Group N`); `color` sets the box/whiskers and
`outlier_color` the outlier dots. CSV/XLSX flatten one row per box as
`Label`, `Low`, `Q1`, `Median`, `Q3`, `High`, `Outliers`; the chart stays
SVG-only (no native Excel chart).

```python
{"type": "chart", "title": "Scores",
 "chart": {"kind": "boxplot", "labels": ["A", "B"],
           "values": [[1, 2, 3, 4, 100], [10, 12, 14]], "outlier_color": "#B03A3A"}}
```

### Histograms

`histogram` charts bin a flat numeric `values` series into frequency bars;
`bins` defaults to `ceil(sqrt(n))` or takes a positive integer. Each bar's
tooltip shows the bin bounds and count, and the chart has an accessible name
with the value and bin counts. CSV/XLSX/DOCX flatten one row per bin as `Bin`
(range text) and `Count`; the chart stays SVG-only (no native Excel chart).

```python
{"type": "chart", "title": "Scores",
 "chart": {"kind": "histogram", "values": [1, 2, 2, 3, 4], "bins": 2}}
```

### Scatter with a numeric x column

A `scatter` chart normally spaces `labels` evenly. Pass a numeric `x` list
paired with `values` to use a real numeric axis: the SVG places points
proportionally, CSV/XLSX keep `X`/`Value` columns and XLSX writes a native
Excel scatter chart (`x` becomes the series x-values, `values` the y-values).
`labels` are optional point names; labels-only scatter stays categorical (SVG
only in XLSX).

```python
{"type": "chart", "title": "Risk vs return",
 "chart": {"kind": "scatter", "x": [1, 2, 3], "values": [10, 20, 15], "color": "#1B7A3D"}}
```

### Native Excel charts

XLSX adds a native Excel chart for `bar` (vertical or horizontal), `line`,
`area`, `stacked`, `radar`, `pie`, `donut` and `scatter` with a numeric `x`.
On axis-based kinds (`bar`/`line`/`area`/`stacked`/`radar`/`scatter`),
`x_title` and `y_title` set the axis titles (validated as strings); `color`
paints the line stroke for `line`/`radar`/`scatter` (plus scatter markers) and
the solid fill for `bar`/`area`/`stacked`. `width` and `height` are positive
pixel integers (the native chart converts them to centimetres at 96 px/in,
defaulting to 600x300), `style` selects an Excel chart style (1-48) and
`legend: false` hides the legend. `gauge`, `heatmap`, `waterfall`, `treemap`,
`funnel`, `bullet`, `boxplot`, `histogram` and labels-only `scatter` remain
SVG-only (their data rows still flatten to CSV/XLSX).

```python
{"type": "chart", "title": "Trend",
 "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20],
           "color": "#1B7A3D", "x_title": "Month", "y_title": "Sales",
           "width": 640, "height": 320, "style": 42, "legend": False}}
```

### Images, watermark and contents

Images are payload data, never paths or URLs: pass a
`data:image/png|jpeg|webp|gif;base64,...` URI (2 MiB decoded max; SVG is
rejected). Use `meta.logo` for the header icon, an `image` section for figures,
and `meta.watermark` for a repeated print mark:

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

A `toc` section links every titled section; PDFs also get bookmarks from the
headings (`pdf_options={"outline": False}` opts out).

### Custom section types

Register a section type in code (`register_section`) or through an
`isis_report_lib.sections` entry point. The renderer receives the raw section
dict and returns HTML; the output always passes through the `html` allow-list
sanitizer, so scripts, event handlers, styles and network references are
dropped. Escape untrusted values with `html.escape` so they stay text:

```python
from html import escape
from isis_report_lib import generate_pdf, register_section

def render_callout(section):
    text = escape(str(section.get("text", "")))
    return f"<div><strong>Note</strong><p>{text}</p></div>"

register_section("callout", render_callout)
payload = {
    "meta": {"title": "Board Pack", "locale": "en-US"},
    "sections": [{"type": "callout", "title": "Notice", "text": "Review before publishing."}],
}
generate_pdf(payload)
```

Built-in section names (`table`, `text`, `kpi`, `chart`, `crosstab`, `image`,
`toc`, `html`) cannot be overridden. In CSV, XLSX, Markdown and text exports a
custom section is flattened to plain text like the `html` section.

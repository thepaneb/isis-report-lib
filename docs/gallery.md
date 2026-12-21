# Gallery

Real outputs, generated from the examples in
[`examples/board_pack.py`](https://github.com/thepaneb/isis-report-lib/blob/main/examples/board_pack.py)
— no mockups or hand-edited screenshots.

## Board pack — composed sections

A board pack with text, a table with totals, KPI cards and two inline SVG
charts, in a single payload.

[![Board pack: highlights, revenue table, KPI cards and bar/line charts](assets/gallery/board-pack.png)](assets/gallery/board-pack.pdf)

[PDF](assets/gallery/board-pack.pdf) ·
[HTML](assets/gallery/board-pack.html) ·
[XLSX](assets/gallery/board-pack.xlsx) ·
[CSV](assets/gallery/board-pack.csv)

The same payload drives every format: PDF and HTML keep the visual layout;
XLSX keeps each table plus a native chart for chart sections; CSV flattens
sections into tables and summary lines. No browser is needed for XLSX/CSV/HTML.

## Account statement — hierarchy and running balance

Nested groups, locale-aware dates and amounts, and a running balance computed
in row order.

[![Account statement with a running balance column](assets/gallery/statement.png)](assets/gallery/statement.pdf)

[PDF](assets/gallery/statement.pdf)

## Theme gallery - brand kits

The same sample report (`THEME_PREVIEW` in `examples/board_pack.py`) rendered
with each built-in `meta.theme`. A theme sets `brand_color`, `strips`,
`header_contrast` and `font`; `meta.accent_color` still wins over the brand
color, and a custom theme object uses the same keys (omitted keys fall back to `default`).

| Theme | Brand color | Strips | Header contrast | Font |
| --- | --- | --- | --- | --- |
| `default` | `#0a2f46` | `#f2f2f2` | `#f1f1f1` | `sans-serif, Arial, Helvetica` |
| `mono` | `#333333` | `#f5f5f5` | `#eeeeee` | `Georgia, 'Times New Roman', serif` |
| `forest` | `#1b7a3d` | `#eef5ef` | `#e8f0e9` | `sans-serif, Arial, Helvetica` |
| `sunset` | `#b8860b` | `#fdf3e3` | `#f7ead2` | `sans-serif, Arial, Helvetica` |
| `ocean` | `#0b5c8a` | `#edf4f8` | `#e3eef5` | `sans-serif, Arial, Helvetica` |
| `slate` | `#3f4a5c` | `#f1f3f6` | `#e8ecf1` | `sans-serif, Arial, Helvetica` |
| `midnight` | `#1f2a44` | `#eef0f6` | `#e3e7f2` | `sans-serif, Arial, Helvetica` |

### Default

![Default theme preview](assets/gallery/theme-default.png)

### Mono

![Mono theme preview](assets/gallery/theme-mono.png)

### Forest

![Forest theme preview](assets/gallery/theme-forest.png)

### Sunset

![Sunset theme preview](assets/gallery/theme-sunset.png)

### Ocean

![Ocean theme preview](assets/gallery/theme-ocean.png)

### Slate

![Slate theme preview](assets/gallery/theme-slate.png)

### Midnight

![Midnight theme preview](assets/gallery/theme-midnight.png)

## Reproduce it

```bash
python examples/board_pack.py        # PDFs next to the example
python scripts/gen_gallery.py        # regenerate the artifacts on this page
```

The gallery is committed so the docs build has no browser dependency; the
script is the source of truth for the PNG covers and the download files.

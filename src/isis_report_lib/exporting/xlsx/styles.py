"""Cell styles, Excel tables, validations and native charts."""

from __future__ import annotations

from typing import Any

from isis_report_lib.models import Column, Table


def _unique_headers(labels: list[str]) -> list[str]:
    """Make header labels unique (Excel tables require distinct column names)."""
    seen: dict[str, int] = {}
    headers = []
    for label in labels:
        base = label.strip() or "Column"
        count = seen.get(base, 0) + 1
        seen[base] = count
        headers.append(base if count == 1 else f"{base} ({count})")
    return headers


def _table_name(base: str, used: set[str]) -> str:
    """Sanitize a table name to Excel's ListObject rules and dedupe it."""
    clean = "".join(char if char.isalnum() or char in "._" else "_" for char in base).strip("_") or "Table"
    if not (clean[0].isalpha() or clean[0] == "_"):
        clean = f"T_{clean}"
    clean = clean[:200]
    name = clean
    index = 2
    while name.lower() in used:
        name = f"{clean[:195]}_{index}"
        index += 1
    used.add(name.lower())
    return name


def _add_validation(ws: Any, header_row: int, column: Column, col_index: int, rows: int) -> None:
    """Apply a field's ``validation`` spec to its data cells."""
    spec = (column.field or {}).get("validation")
    if not spec or rows < 1:
        return
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    if spec["type"] == "list":
        validation = DataValidation(type="list", formula1='"' + ",".join(spec["values"]) + '"', allow_blank=True)
    else:
        low, high = spec.get("min"), spec.get("max")
        if low is not None and high is not None:
            validation = DataValidation(type="decimal", operator="between", formula1=str(low), formula2=str(high), allow_blank=True)
        elif low is not None:
            validation = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1=str(low), allow_blank=True)
        else:
            validation = DataValidation(type="decimal", operator="lessThanOrEqual", formula1=str(high), allow_blank=True)
    letter = get_column_letter(col_index + 1)
    validation.add(f"{letter}{header_row + 1}:{letter}{header_row + rows}")
    if hasattr(ws, "add_data_validation"):
        ws.add_data_validation(validation)
    else:  # write-only worksheet: append to the validation list directly
        ws.data_validations.append(validation)


def _explicit_width(column: Column, computed: float) -> float:
    """Excel column width from the field width: ``ch`` exact, ``%`` scales computed."""
    width = (column.field or {}).get("width")
    if not isinstance(width, str):
        return computed
    try:
        if width.endswith("ch"):
            return float(width[:-2])
        if width.endswith("%"):
            return computed * float(width[:-1]) / 100
    except ValueError:
        return computed
    return computed


def _apply_row_style(
    cell: Any,
    style: dict[str, Any],
    *,
    font_cache: dict[tuple[Any, ...], Any] | None = None,
    fill_cache: dict[str, Any] | None = None,
) -> None:
    """Layer a row-level style under the cell (fill and font)."""
    from openpyxl.styles import Font, PatternFill

    if style.get("background"):
        color = style["background"]
        if fill_cache is None:
            cell.fill = PatternFill("solid", fgColor=_argb(color))
        else:
            fill = fill_cache.get(color)
            if fill is None:
                fill = fill_cache[color] = PatternFill("solid", fgColor=_argb(color))
            cell.fill = fill
    if style.get("color") or style.get("bold") or style.get("italic"):
        color = _argb(style["color"]) if style.get("color") else cell.font.color
        is_bold = bool(style.get("bold", cell.font.bold or False))
        italic = bool(style.get("italic", cell.font.italic or False))
        if font_cache is None:
            cell.font = Font(color=color, bold=is_bold, italic=italic)
        else:
            key = (color, is_bold, italic)
            font = font_cache.get(key)
            if font is None:
                font = font_cache[key] = Font(color=color, bold=is_bold, italic=italic)
            cell.font = font


def _add_excel_table(ws: Any, header_row: int, headers: list[str], rows: int, name: str) -> None:
    """Wrap the header + data range in an Excel table (ListObject)."""
    import warnings

    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.filters import AutoFilter
    from openpyxl.worksheet.table import Table as ExcelTable
    from openpyxl.worksheet.table import TableColumn, TableStyleInfo

    ref = f"A{header_row}:{get_column_letter(len(headers))}{header_row + rows}"
    table = ExcelTable(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium9", showRowStripes=True)
    table.tableColumns = [TableColumn(id=index, name=header) for index, header in enumerate(headers, start=1)]
    table.autoFilter = AutoFilter(ref=ref)
    with warnings.catch_warnings():
        # openpyxl warns because write-only sheets have no cells to read the
        # column names from; we set tableColumns above.
        warnings.filterwarnings("ignore", message="In write-only mode you must add table columns manually")
        ws.add_table(table)


def _apply_data_bars(ws: Any, header_row: int, table: Table) -> None:
    """Native Excel data bars for columns whose field sets ``data_bar: true``."""
    from openpyxl.formatting.rule import DataBarRule
    from openpyxl.utils import get_column_letter

    if not table.rows:
        return
    for col, column in enumerate(table.columns, start=1):
        if not isinstance(column.field, dict) or column.field.get("data_bar") is not True:
            continue
        raw_values = [record.get(column.key) for record in table.rows]
        numbers = [float(v) for v in raw_values if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(numbers) < 1 or min(numbers) >= max(numbers):
            continue
        letter = get_column_letter(col)
        first, last = header_row + 1, header_row + len(table.rows)
        ws.conditional_formatting.add(
            f"{letter}{first}:{letter}{last}",
            DataBarRule(start_type="num", start_value=min(numbers), end_type="num", end_value=max(numbers), color="FF0A2F46"),
        )


def _chart_color(spec: dict[str, Any]) -> str | None:
    """Normalize a chart spec ``color`` (``#rgb``/``#rrggbb``) or return ``None``."""
    color = spec.get("color")
    if isinstance(color, str) and len(color.lstrip("#")) in (3, 6):
        return _argb(color)
    return None


def _apply_axis_titles(chart: Any, spec: dict[str, Any]) -> None:
    """Apply chart spec ``x_title``/``y_title`` to a native chart with axes."""
    x_title = spec.get("x_title")
    if isinstance(x_title, str) and x_title:
        chart.x_axis.title = x_title
    y_title = spec.get("y_title")
    if isinstance(y_title, str) and y_title:
        chart.y_axis.title = y_title


_CHART_PIXELS_PER_CM = 96 / 2.54


def _chart_pixel_option(spec: dict[str, Any], key: str, default: int) -> int:
    value = spec.get(key)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return default


def _apply_chart_options(chart: Any, spec: dict[str, Any]) -> None:
    """Apply native chart dimensions (pixels -> cm), style and legend visibility."""
    chart.width = _chart_pixel_option(spec, "width", 600) / _CHART_PIXELS_PER_CM
    chart.height = _chart_pixel_option(spec, "height", 300) / _CHART_PIXELS_PER_CM
    style = spec.get("style")
    chart.style = style if isinstance(style, int) and not isinstance(style, bool) and 1 <= style <= 48 else 10
    if spec.get("legend") is False:
        chart.legend = None


def _add_native_chart(ws: Any, header_row: int, table: Table) -> None:
    """Add a native Excel chart next to a chart section's data (openpyxl)."""
    from openpyxl.chart import (
        AreaChart,
        BarChart,
        DoughnutChart,
        LineChart,
        PieChart,
        RadarChart,
        Reference,
        ScatterChart,
        Series,
    )

    if not table.chart or not table.rows:
        return
    kind = table.chart.get("kind", "bar")
    if kind == "scatter":
        if not table.chart.get("numeric_x"):
            return
        scatter = ScatterChart()
        xvalues = Reference(ws, min_col=1, min_row=header_row + 1, max_row=header_row + len(table.rows))
        yvalues = Reference(ws, min_col=2, min_row=header_row, max_row=header_row + len(table.rows))
        scatter_series = Series(yvalues, xvalues, title_from_data=True)
        scatter_series.marker.symbol = "circle"
        scatter_series.marker.size = 6
        color = _chart_color(table.chart)
        if color is not None:
            scatter_series.graphicalProperties.line.solidFill = color
            scatter_series.graphicalProperties.line.width = 22000
            scatter_series.marker.graphicalProperties.solidFill = color
        scatter.series.append(scatter_series)
        scatter.title = str(table.chart.get("title") or table.key)
        _apply_axis_titles(scatter, table.chart)
        _apply_chart_options(scatter, table.chart)
        ws.add_chart(scatter, f"D{header_row}")
        return
    if kind in ("gauge", "heatmap", "waterfall", "treemap", "funnel", "bullet", "boxplot", "box", "histogram"):
        return
    data = Reference(ws, min_col=2, min_row=header_row, max_row=header_row + len(table.rows))
    categories = Reference(ws, min_col=1, min_row=header_row + 1, max_row=header_row + len(table.rows))
    if kind == "line":
        chart: Any = LineChart()
    elif kind == "area":
        chart = AreaChart()
    elif kind == "pie":
        chart = PieChart()
    elif kind == "donut":
        chart = DoughnutChart()
    elif kind == "radar":
        chart = RadarChart()
    elif kind == "stacked":
        chart = BarChart()
        chart.grouping = "stacked"
        chart.overlap = 100
    else:
        chart = BarChart()
        if table.chart.get("orientation") == "horizontal":
            chart.type = "bar"
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(categories)
    chart.title = str(table.chart.get("title") or table.key)
    if kind in ("bar", "line", "area", "radar", "stacked"):
        _apply_axis_titles(chart, table.chart)
    _apply_chart_options(chart, table.chart)
    color = _chart_color(table.chart)
    if color is not None:
        for series in chart.series:
            if kind in ("line", "radar"):
                series.graphicalProperties.line.solidFill = color
                series.graphicalProperties.line.width = 22000
            elif kind in ("bar", "stacked", "area"):
                series.graphicalProperties.solidFill = color
    ws.add_chart(chart, f"D{header_row}")


def _sheet_name(base: str, used: set[str]) -> str:
    """Sanitize an Excel sheet name (≤31 chars, no \\ / * ? : [ ]) and dedupe."""
    clean = "".join(c if c not in "\\/*?:[]" else "-" for c in base).strip() or "Sheet"
    name, i = clean[:31], 2
    while name in used:
        suffix = f"_{i}"
        name, i = clean[: 31 - len(suffix)] + suffix, i + 1
    used.add(name)
    return name


def _argb(spec: str) -> str:
    """Normalize a ``#rrggbb``/``rrggbb`` color to openpyxl's ``AARRGGBB`` (opaque)."""
    hexpart = spec.lstrip("#")
    if len(hexpart) == 3:
        hexpart = "".join(c * 2 for c in hexpart)
    return f"FF{hexpart}" if len(hexpart) == 6 else hexpart


def _xlsx_part_styles(meta: dict[str, Any]) -> tuple[Any, Any, Any]:
    """(header font, header fill, title font) honoring ``meta.style``."""
    from openpyxl.styles import Font, PatternFill

    styles = meta.get("style") or {}
    header = styles.get("header") or {}
    title = styles.get("title") or {}
    header_font = Font(
        bold=header.get("bold", True),
        italic=header.get("italic", False),
        color=_argb(header.get("color", "FFFFFF")),
    )
    header_fill = PatternFill(
        "solid", fgColor=_argb(header.get("background", (meta.get("theme_tokens") or {}).get("brand_color", "0A2F46")))
    )
    title_font = Font(
        bold=title.get("bold", True),
        italic=title.get("italic", False),
        size=14,
        color=_argb(title["color"]) if title.get("color") else None,
    )
    return header_font, header_fill, title_font

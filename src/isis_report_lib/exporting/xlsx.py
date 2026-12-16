"""XLSX writer: the openpyxl fallback and the optional native core."""

from __future__ import annotations

from typing import Any, TypedDict

from isis_report_lib.exporting.values import (
    _column_label,
    _currency_symbol,
    _guard_formula,
    _native_value,
    _number_format,
)
from isis_report_lib.models import Column, Table


class XlsxOptions(TypedDict, total=False):
    """Options for the XLSX writer.

    ``excel_table`` wraps every data table in an Excel table (ListObject with
    its own filter and structured reference); ``totals_formula`` writes live
    ``SUBTOTAL`` formulas in total rows; ``reproducible`` rewrites the zip with
    fixed timestamps and document dates for byte-stable output. The first two
    disable the native fast path.
    """

    excel_table: bool
    totals_formula: bool
    reproducible: bool


_XLSX_OPTION_KEYS = {"excel_table", "totals_formula", "reproducible"}


def _make_reproducible(data: bytes) -> bytes:
    """Rewrite an XLSX zip with fixed entry timestamps and document dates."""
    import re
    import zipfile
    from io import BytesIO

    fixed = (1980, 1, 1, 0, 0, 0)
    stamp = b"1970-01-01T00:00:00Z"
    source = zipfile.ZipFile(BytesIO(data))
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            content = source.read(info.filename)
            if info.filename == "docProps/core.xml":
                for tag in (b"created", b"modified"):
                    content = re.sub(
                        rb"(<dcterms:" + tag + rb"[^>]*>)[^<]*(</dcterms:" + tag + rb">)",
                        rb"\g<1>" + stamp + rb"\g<2>",
                        content,
                    )
            entry = zipfile.ZipInfo(info.filename, date_time=fixed)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = info.external_attr
            target.writestr(entry, content)
    source.close()
    return output.getvalue()


def _normalize_xlsx_options(options: dict[str, Any] | None) -> dict[str, Any]:
    from isis_report_lib.errors import ExportError

    if options is None:
        return {}
    if not isinstance(options, dict):
        raise ExportError("XLSX options must be an object")
    unknown = set(options) - _XLSX_OPTION_KEYS
    if unknown:
        raise ExportError(f"Unsupported XLSX options: {', '.join(sorted(unknown))}")
    for key in _XLSX_OPTION_KEYS:
        if key in options and not isinstance(options[key], bool):
            raise ExportError(f"XLSX {key} must be a boolean")
    return dict(options)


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


_SUBTOTAL_CODES = {"sum": 109, "avg": 101, "count": 103, "min": 105, "max": 104}


def _subtotal_formula(column: Column, col_index: int, header_row: int, total_pos: int) -> str | None:
    """Live SUBTOTAL formula for a total row (None when unsupported).

    The range starts at the first data row; Excel's SUBTOTAL ignores the
    nested SUBTOTAL results, so group totals never double-count.
    """
    from openpyxl.utils import get_column_letter

    aggregate = (column.field or {}).get("aggregate")
    code = _SUBTOTAL_CODES.get(aggregate) if aggregate else None
    if code is None or total_pos < 1:
        return None
    letter = get_column_letter(col_index + 1)
    first = header_row + 1
    last = header_row + total_pos
    if last < first:
        return None
    return f"=SUBTOTAL({code},{letter}{first}:{letter}{last})"


def _native_unsupported(tables: list[Table], options: dict[str, Any]) -> bool:
    """True when an option or field feature is not covered by the native core."""
    if options.get("excel_table") or options.get("totals_formula"):
        return True
    return any(column.field.get("validation") for table in tables for column in table.columns)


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


def _require_openpyxl():
    """Import openpyxl lazily so it stays an optional dependency."""
    try:
        import openpyxl

        return openpyxl
    except ImportError as e:
        raise ImportError("XLSX export requires the 'xlsx' extra: pip install isis-report-lib[xlsx]") from e


def _native_xlsx() -> Any:
    """Return the optional native XLSX writer, or ``None`` when it is not built."""
    try:
        import importlib

        return importlib.import_module("isis_report_core")
    except ImportError:
        return None


def _native_workbook(
    native: Any,
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any],
) -> bytes | None:
    """Write the workbook with the native core, or return ``None`` to fall back.

    The fast path covers the simple table case only: no charts, data bars,
    cell rules, color scales, date values or empty-table notes. Everything
    else stays on openpyxl.
    """
    from isis_report_lib.formatting import field_text

    if not tables and not summaries:
        return None
    if meta.get("style"):
        # Location-based styling lives in the openpyxl writer.
        return None
    currency_symbol = _currency_symbol(meta)
    used: set[str] = set()
    sheets: list[dict[str, Any]] = []
    for table in tables:
        if table.chart or (not table.rows and table.note):
            return None
        for column in table.columns:
            field_def = column.field if isinstance(column.field, dict) else {}
            if column.rules or field_def.get("data_bar") or field_def.get("color_scale") or field_def.get("spanner"):
                return None
        rows: list[list[Any]] = []
        for record in table.rows:
            row: list[Any] = []
            for column in table.columns:
                raw = record.get(column.key)
                mapped = field_text(raw, column.field)
                value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
                value = _guard_formula(value, raw)
                if value is not None and not isinstance(value, (bool, int, float, str)):
                    return None
                row.append(value)
            rows.append(row)
        sheets.append(
            {
                "name": _sheet_name(table.key, used),
                "title": meta.get("title"),
                "sub_title": meta.get("sub_title"),
                "header": [_column_label(column) for column in table.columns],
                "rows": rows,
                "total_rows": [index in table.total_rows for index in range(len(rows))],
                "number_formats": [_number_format(column.mask, currency_symbol) for column in table.columns],
                "repeat_header": True,
                "freeze_header": True,
                "auto_filter": True,
                "width_mins": [10] * len(table.columns),
                "width_maxes": [50] * len(table.columns),
            }
        )
    if summaries:
        rows = []
        cell_formats = []
        for index, (label, value, mask) in enumerate(summaries):
            native_value = _native_value(value, mask)
            rows.append([label, native_value])
            number_format = _number_format(mask, currency_symbol)
            if number_format and isinstance(native_value, (int, float)) and not isinstance(native_value, bool):
                cell_formats.append([index, 1, number_format])
        sheets.append(
            {
                "name": _sheet_name("Summary", used),
                "title": meta.get("title"),
                "header": ["Item", "Value"],
                "rows": rows,
                "cell_formats": cell_formats,
                "width_mins": [4, 5],
                "width_maxes": [60, 30],
            }
        )
    note_rows: list[tuple[str, str, str]] = []
    if meta.get("source_note"):
        note_rows.append(("", "source", str(meta["source_note"])))
    for table in tables:
        for ref, text in table.notes:
            note_rows.append((table.key, ref, text))
    if note_rows:
        sheets.append(
            {
                "name": _sheet_name("Notes", used),
                "header": ["Table", "Ref", "Note"],
                "rows": [[key, ref, text] for key, ref, text in note_rows],
                "width_mins": [5, 3, 4],
                "width_maxes": [40, 12, 80],
            }
        )
    try:
        return native.write_workbook(sheets)
    except ValueError:
        # Unsupported value/format at the boundary: keep the openpyxl output.
        return None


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


def _add_native_chart(ws: Any, header_row: int, table: Table) -> None:
    """Add a native Excel chart next to a chart section's data (openpyxl)."""
    from openpyxl.chart import AreaChart, BarChart, DoughnutChart, LineChart, PieChart, Reference

    if not table.chart or not table.rows:
        return
    kind = table.chart.get("kind", "bar")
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
    else:
        chart = BarChart()
        if table.chart.get("orientation") == "horizontal":
            chart.type = "bar"
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(categories)
    chart.title = str(table.chart.get("title") or table.key)
    chart.height = 8
    chart.width = 16
    chart.style = 10
    color = table.chart.get("color")
    if isinstance(color, str) and len(color.lstrip("#")) in (3, 6) and kind in ("bar", "line"):
        for series in chart.series:
            if kind == "line":
                series.graphicalProperties.line.solidFill = _argb(color)
                series.graphicalProperties.line.width = 22000
            else:
                series.graphicalProperties.solidFill = _argb(color)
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


def write_workbook(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    stream: Any = None,
    options: dict[str, Any] | None = None,
) -> None:
    """Write an .xlsx workbook to a binary file-like object from collected tables."""
    if stream is None:
        raise ValueError("write_workbook requires a binary stream")
    import io

    _require_openpyxl()  # friendly error when the optional dependency is missing
    xlsx_options = _normalize_xlsx_options(options)
    target = io.BytesIO() if xlsx_options.get("reproducible") else stream

    native = _native_xlsx()
    if native is not None and not _native_unsupported(tables, xlsx_options):
        native_bytes = _native_workbook(native, tables, summaries, meta or {})
        if native_bytes is not None:
            target.write(native_bytes)
            if target is not stream:
                stream.write(_make_reproducible(target.getvalue()))
            return

    meta = meta or {}
    if _needs_random_access(tables):
        _write_random_access(tables, summaries, meta, target, xlsx_options)
    else:
        _write_only(tables, summaries, meta, target, xlsx_options)
    if target is not stream:
        stream.write(_make_reproducible(target.getvalue()))


def _needs_random_access(tables: list[Table]) -> bool:
    """True when a table needs openpyxl's random-access worksheet (charts, spanners)."""
    return any(table.chart or any(column.field.get("spanner") for column in table.columns) for table in tables)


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
    header_fill = PatternFill("solid", fgColor=_argb(header.get("background", "0A2F46")))
    title_font = Font(
        bold=title.get("bold", True),
        italic=title.get("italic", False),
        size=14,
        color=_argb(title["color"]) if title.get("color") else None,
    )
    return header_font, header_fill, title_font


def _write_cell(
    ws: Any,
    value: Any,
    *,
    font: Any = None,
    fill: Any = None,
    border: Any = None,
    number_format: str | None = None,
    alignment: Any = None,
) -> Any:
    """Build a styled WriteOnlyCell."""
    from openpyxl.cell import WriteOnlyCell

    cell = WriteOnlyCell(ws, value=value)
    if font is not None:
        cell.font = font
    if fill is not None:
        cell.fill = fill
    if border is not None:
        cell.border = border
    if number_format:
        cell.number_format = number_format
    if alignment is not None:
        cell.alignment = alignment
    return cell


def _iter_rows(table: Table):
    """Yield [(raw, column, value)] per row using the same mapping as the XLSX path."""
    from isis_report_lib.formatting import field_text

    for record in table.rows:
        row = []
        for column in table.columns:
            raw = record.get(column.key)
            mapped = field_text(raw, column.field)
            value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
            row.append((raw, column, _guard_formula(value, raw)))
        yield row


def _write_only(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any],
    stream: Any,
    options: dict[str, Any] | None = None,
) -> None:
    """Write sequentially with openpyxl's write-only workbook (low memory)."""
    options = options or {}
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook import Workbook

    from isis_report_lib.formatting import cell_style_dict, scale_fill

    currency_symbol = _currency_symbol(meta)
    wb = Workbook(write_only=True)
    used: set[str] = set()
    table_names: set[str] = set()
    header_font, header_fill, title_font = _xlsx_part_styles(meta)
    bold = Font(bold=True)
    note_font = Font(italic=True, color=_argb("6B7280"))
    thin_top = Border(top=Side(style="thin"))
    wrap = Alignment(vertical="center", wrap_text=False)

    def new_sheet(name: str):
        return wb.create_sheet(title=_sheet_name(name, used))

    def style_cell(cell: Any, raw: Any, column: Column) -> None:
        style = cell_style_dict(raw, {"cell_rules": column.rules})
        if style:
            cell.font = Font(
                color=_argb(style["color"]) if style.get("color") else cell.font.color,
                bold=bool(style.get("bold", cell.font.bold or False)),
                italic=bool(style.get("italic", cell.font.italic or False)),
            )
        if style.get("background"):
            cell.fill = PatternFill("solid", fgColor=_argb(style["background"]))
        elif (fill := scale_fill(raw, column.field)) is not None:
            cell.fill = PatternFill("solid", fgColor=_argb(fill))

    if not tables and not summaries:
        ws = new_sheet(meta.get("title") or "Report")
        ws.append([meta.get("title") or "Report"])
        wb.save(stream)
        return

    for table in tables:
        formats = [_number_format(column.mask, currency_symbol) for column in table.columns]
        headers = _unique_headers([_column_label(column) for column in table.columns])
        use_table = bool(options.get("excel_table")) and bool(table.rows) and bool(table.columns)
        widths = [len(header) for header in headers]
        for row in _iter_rows(table):
            for index, (_raw, _column, value) in enumerate(row):
                widths[index] = max(widths[index], len(str(value if value is not None else "")))
        ws = new_sheet(table.key)
        for index, width in enumerate(widths):
            ws.column_dimensions[get_column_letter(index + 1)].width = min(max(width + 2, 10), 50)
        row_idx = 1
        if meta.get("title"):
            row_idx += 1
        if meta.get("sub_title"):
            row_idx += 1
        header_row = row_idx
        if table.columns:
            # Sheet views and print settings are written with the sheet header,
            # so they must be set before the first append.
            ws.print_title_rows = f"{header_row}:{header_row}"
            ws.freeze_panes = f"A{header_row + 1}"
            if not use_table:
                ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(table.columns))}{header_row}"
        if meta.get("title"):
            ws.append([_write_cell(ws, meta["title"], font=title_font)])
        if meta.get("sub_title"):
            ws.append([_write_cell(ws, meta["sub_title"])])
        ws.append([_write_cell(ws, header, font=header_font, fill=header_fill, alignment=wrap) for header in headers])
        if not table.rows and table.note:
            ws.append([_write_cell(ws, table.note, font=note_font)])
        for pos, row in enumerate(_iter_rows(table)):
            is_total = pos in table.total_rows
            cells = []
            for index, (raw, column, value) in enumerate(row):
                cell = _write_cell(ws, value)
                if is_total:
                    cell.font = bold
                    cell.border = thin_top
                style_cell(cell, raw, column)
                number_format = formats[index]
                if number_format and isinstance(value, (int, float)):
                    cell.number_format = number_format
                if is_total and options.get("totals_formula"):
                    formula = _subtotal_formula(column, index, header_row, pos)
                    if formula:
                        cell.value = formula
                cell.alignment = wrap
                cells.append(cell)
            ws.append(cells)
        _apply_data_bars(ws, header_row, table)
        for index, column in enumerate(table.columns):
            _add_validation(ws, header_row, column, index, len(table.rows))
        if use_table:
            _add_excel_table(ws, header_row, headers, len(table.rows), _table_name(table.key, table_names))

    if summaries:
        widths = [4, 5]
        rows = []
        for label, value, mask in summaries:
            native = _native_value(value, mask)
            rows.append((label, native, _number_format(mask, currency_symbol)))
            widths[0] = max(widths[0], len(str(label)))
            widths[1] = max(widths[1], len(str(native if native is not None else "")))
        ws = new_sheet("Summary")
        ws.column_dimensions["A"].width = min(widths[0] + 2, 60)
        ws.column_dimensions["B"].width = min(widths[1] + 2, 30)
        if meta.get("title"):
            ws.append([_write_cell(ws, meta["title"], font=title_font)])
        ws.append(
            [
                _write_cell(ws, "Item", font=header_font, fill=header_fill),
                _write_cell(ws, "Value", font=header_font, fill=header_fill),
            ]
        )
        for label, native, number_format in rows:
            cell = _write_cell(ws, native)
            if number_format and isinstance(native, (int, float)):
                cell.number_format = number_format
            ws.append([_write_cell(ws, label), cell])

    note_rows: list[tuple[str, str, str]] = []
    if meta.get("source_note"):
        note_rows.append(("", "source", meta["source_note"]))
    for table in tables:
        for ref, text in table.notes:
            note_rows.append((table.key, ref, text))
    if note_rows:
        widths = [5, 3, 4]
        for table_key, ref, text in note_rows:
            widths[0] = max(widths[0], len(table_key))
            widths[1] = max(widths[1], len(ref))
            widths[2] = max(widths[2], len(text))
        ws = new_sheet("Notes")
        ws.column_dimensions["A"].width = min(widths[0] + 2, 40)
        ws.column_dimensions["B"].width = min(widths[1] + 2, 12)
        ws.column_dimensions["C"].width = min(widths[2] + 2, 80)
        ws.append(
            [
                _write_cell(ws, "Table", font=header_font, fill=header_fill),
                _write_cell(ws, "Ref", font=header_font, fill=header_fill),
                _write_cell(ws, "Note", font=header_font, fill=header_fill),
            ]
        )
        for table_key, ref, text in note_rows:
            ws.append([table_key, ref, text])

    wb.save(stream)


def _write_random_access(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any],
    stream: Any,
    options: dict[str, Any] | None = None,
) -> None:
    options = options or {}
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.workbook import Workbook

    currency_symbol = _currency_symbol(meta)

    wb = Workbook()
    used: set[str] = set()
    table_names: set[str] = set()
    first = True

    def new_sheet(name: str):
        nonlocal first
        sheet = wb.active if first else wb.create_sheet()
        if sheet is None:
            raise RuntimeError("openpyxl returned no worksheet")
        first = False
        sheet.title = _sheet_name(name, used)
        return sheet

    from isis_report_lib.formatting import cell_style_dict, field_text, scale_fill

    header_font, header_fill, title_font = _xlsx_part_styles(meta)
    bold = Font(bold=True)
    note_font = Font(italic=True, color=_argb("6B7280"))
    thin_top = Border(top=Side(style="thin"))
    wrap = Alignment(vertical="center", wrap_text=False)

    def apply_cell_style(cell, raw_value: Any, column) -> None:
        """Layer conditional formatting over the cell (no-op without matching rules)."""
        style = cell_style_dict(raw_value, {"cell_rules": column.rules})
        if style:
            cell.font = Font(
                color=_argb(style["color"]) if style.get("color") else cell.font.color,
                bold=bool(style.get("bold", cell.font.bold or False)),
                italic=bool(style.get("italic", cell.font.italic or False)),
            )
        if style.get("background"):
            cell.fill = PatternFill("solid", fgColor=_argb(style["background"]))
        elif (fill := scale_fill(raw_value, column.field)) is not None:
            cell.fill = PatternFill("solid", fgColor=_argb(fill))

    if not tables and not summaries:
        ws = new_sheet(meta.get("title") or "Report")
        ws["A1"] = meta.get("title") or "Report"
        wb.save(stream)
        return

    for table in tables:
        ws = new_sheet(table.key)
        headers = _unique_headers([_column_label(column) for column in table.columns])
        use_table = bool(options.get("excel_table")) and bool(table.rows) and bool(table.columns)
        widths: list[int] = [0] * len(table.columns)
        row_idx = 1
        if meta.get("title"):
            ws.cell(row=row_idx, column=1, value=meta["title"]).font = title_font
            row_idx += 1
        if meta.get("sub_title"):
            ws.cell(row=row_idx, column=1, value=meta["sub_title"])
            row_idx += 1
        header_row = row_idx
        spanner_row = None
        if any(column.field.get("spanner") for column in table.columns):
            spanner_row = header_row
            for index, column in enumerate(table.columns):
                span = column.field.get("spanner_span") or 0
                if not span:
                    continue
                cell = ws.cell(row=spanner_row, column=index + 1, value=column.field["spanner"])
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if span > 1:
                    ws.merge_cells(start_row=spanner_row, start_column=index + 1, end_row=spanner_row, end_column=index + span)
            row_idx += 1
            header_row = row_idx
        for col, header_label in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=col, value=header_label)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = wrap
            widths[col - 1] = max(widths[col - 1], len(header_label))
        # Print polish: repeat the header on every printed page, freeze below
        # it and offer column filters (an Excel table brings its own filter).
        if table.columns:
            first_col = ws.cell(row=header_row, column=1).column_letter
            last_col = ws.cell(row=header_row, column=len(table.columns)).column_letter
            ws.print_title_rows = f"{spanner_row}:{header_row}" if spanner_row is not None else f"{header_row}:{header_row}"
            ws.freeze_panes = ws.cell(row=header_row + 1, column=1).coordinate
            if not use_table:
                ws.auto_filter.ref = f"{first_col}{header_row}:{last_col}{header_row}"
        if not table.rows and table.note:
            row_idx += 1
            cell = ws.cell(row=row_idx, column=1, value=table.note)
            cell.font = note_font
            if widths:
                widths[0] = max(widths[0], len(table.note))
        for pos, record in enumerate(table.rows):
            row_idx += 1
            is_total = pos in table.total_rows
            for col, column in enumerate(table.columns, start=1):
                raw = record.get(column.key)
                mapped = field_text(raw, column.field)
                value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
                value = _guard_formula(value, raw)
                cell = ws.cell(row=row_idx, column=col, value=value)
                if is_total:
                    cell.font = bold
                    cell.border = thin_top
                apply_cell_style(cell, raw, column)
                number_format = _number_format(column.mask, currency_symbol)
                if number_format and isinstance(value, (int, float)):
                    cell.number_format = number_format
                if is_total and options.get("totals_formula"):
                    formula = _subtotal_formula(column, col - 1, header_row, pos)
                    if formula:
                        cell.value = formula
                cell.alignment = wrap
                widths[col - 1] = max(widths[col - 1], len(str(value if value is not None else "")))
        for col, width in enumerate(widths, start=1):
            ws.column_dimensions[ws.cell(row=header_row, column=col).column_letter].width = min(max(width + 2, 10), 50)
        _apply_data_bars(ws, header_row, table)
        _add_native_chart(ws, header_row, table)
        for index, column in enumerate(table.columns):
            _add_validation(ws, header_row, column, index, len(table.rows))
        if use_table:
            _add_excel_table(ws, header_row, headers, len(table.rows), _table_name(table.key, table_names))

    if summaries:
        ws = new_sheet("Summary")
        row_idx = 1
        if meta.get("title"):
            ws.cell(row=row_idx, column=1, value=meta["title"]).font = title_font
            row_idx += 1
        ws.cell(row=row_idx, column=1, value="Item").font = header_font
        ws.cell(row=row_idx, column=1).fill = header_fill
        ws.cell(row=row_idx, column=2, value="Value").font = header_font
        ws.cell(row=row_idx, column=2).fill = header_fill
        widths = [4, 5]
        for label, value, mask in summaries:
            row_idx += 1
            ws.cell(row=row_idx, column=1, value=label)
            native = _native_value(value, mask)
            cell = ws.cell(row=row_idx, column=2, value=native)
            number_format = _number_format(mask, currency_symbol)
            if number_format and isinstance(native, (int, float)):
                cell.number_format = number_format
            widths[0] = max(widths[0], len(str(label)))
            widths[1] = max(widths[1], len(str(native if native is not None else "")))
        ws.column_dimensions["A"].width = min(widths[0] + 2, 60)
        ws.column_dimensions["B"].width = min(widths[1] + 2, 30)

    note_rows: list[tuple[str, str, str]] = []
    if meta.get("source_note"):
        note_rows.append(("", "source", meta["source_note"]))
    for table in tables:
        for ref, text in table.notes:
            note_rows.append((table.key, ref, text))
    if note_rows:
        ws = new_sheet("Notes")
        ws.cell(row=1, column=1, value="Table").font = header_font
        ws.cell(row=1, column=1).fill = header_fill
        ws.cell(row=1, column=2, value="Ref").font = header_font
        ws.cell(row=1, column=2).fill = header_fill
        ws.cell(row=1, column=3, value="Note").font = header_font
        ws.cell(row=1, column=3).fill = header_fill
        widths = [5, 3, 4]
        for row_idx, (table_key, ref, text) in enumerate(note_rows, start=2):
            ws.cell(row=row_idx, column=1, value=table_key)
            ws.cell(row=row_idx, column=2, value=ref)
            ws.cell(row=row_idx, column=3, value=text)
            widths[0] = max(widths[0], len(table_key))
            widths[1] = max(widths[1], len(ref))
            widths[2] = max(widths[2], len(text))
        ws.column_dimensions["A"].width = min(widths[0] + 2, 40)
        ws.column_dimensions["B"].width = min(widths[1] + 2, 12)
        ws.column_dimensions["C"].width = min(widths[2] + 2, 80)

    wb.save(stream)


def build_workbook(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> bytes:
    """Build an .xlsx workbook (returned as bytes) from collected tables."""
    import io

    buffer = io.BytesIO()
    write_workbook(tables, summaries, meta, buffer, options)
    return buffer.getvalue()

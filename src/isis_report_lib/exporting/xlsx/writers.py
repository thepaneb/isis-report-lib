"""The openpyxl writers (write-only and random-access) and the public API."""

from __future__ import annotations

import io
from typing import Any

from isis_report_lib.exporting.values import (
    _column_label,
    _currency_symbol,
    _document_properties,
    _guard_formula,
    _native_value,
    _number_format,
)
from isis_report_lib.exporting.xlsx import native as _native
from isis_report_lib.exporting.xlsx.options import _make_reproducible, _normalize_xlsx_options
from isis_report_lib.exporting.xlsx.sparklines import inject_sparklines
from isis_report_lib.exporting.xlsx.styles import (
    _add_excel_table,
    _add_native_chart,
    _add_validation,
    _apply_data_bars,
    _apply_row_style,
    _argb,
    _explicit_width,
    _sheet_name,
    _table_name,
    _unique_headers,
    _xlsx_part_styles,
)
from isis_report_lib.models import Column, Table


def _require_openpyxl():
    """Import openpyxl lazily so it stays an optional dependency."""
    try:
        import openpyxl

        return openpyxl
    except ImportError as e:
        raise ImportError("XLSX export requires the 'xlsx' extra: pip install isis-report-lib[xlsx]") from e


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

    _require_openpyxl()  # friendly error when the optional dependency is missing
    xlsx_options = _normalize_xlsx_options(options)
    target = io.BytesIO() if xlsx_options.get("reproducible") else stream

    native = _native._native_xlsx()
    if native is not None and not _native._native_unsupported(tables, xlsx_options):
        native_bytes = _native._native_workbook(native, tables, summaries, meta or {})
        if native_bytes is not None:
            target.write(native_bytes)
            if target is not stream:
                stream.write(_make_reproducible(target.getvalue()))
            return

    meta = meta or {}
    if _needs_random_access(tables) or xlsx_options.get("merge_title"):
        _write_random_access(tables, summaries, meta, target, xlsx_options)
    else:
        _write_only(tables, summaries, meta, target, xlsx_options)
    if target is not stream:
        stream.write(_make_reproducible(target.getvalue()))


def _needs_random_access(tables: list[Table]) -> bool:
    """True when a table needs openpyxl's random-access worksheet (charts, spanners)."""
    return any(table.chart or any(column.field.get("spanner") for column in table.columns) for table in tables)


def _footer_text(meta: dict[str, Any]) -> str | None:
    footer = meta.get("footer")
    if not isinstance(footer, dict):
        return None
    lines = footer.get("lines")
    if not isinstance(lines, list):
        text = footer.get("text")
        lines = text.splitlines() if isinstance(text, str) and text else []
    lines = [str(line).strip() for line in lines if str(line).strip()]
    if not lines:
        return None
    return " | ".join(lines)


def _apply_print_footer(ws: Any, meta: dict[str, Any]) -> None:
    text = _footer_text(meta)
    if not text:
        return
    # Excel header/footer sections use &L/&C/&R markers; escape literal ampersands.
    safe = text.replace("&", "&&")
    ws.oddFooter.center.text = safe
    ws.evenFooter.center.text = safe


def _apply_workbook_properties(wb: Any, meta: dict[str, Any]) -> None:
    """Populate workbook core properties from ``meta`` (empty values omitted)."""
    properties = _document_properties(meta)
    if not properties:
        return
    workbook_properties = wb.properties
    if "title" in properties:
        workbook_properties.title = properties["title"]
    if "subject" in properties:
        workbook_properties.subject = properties["subject"]
    if "author" in properties:
        workbook_properties.creator = properties["author"]
    if "description" in properties:
        workbook_properties.description = properties["description"]
    if "language" in properties:
        workbook_properties.language = properties["language"]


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
            if isinstance(column.field, dict) and column.field.get("image"):
                # Data-URI images are embedded in HTML only; the sheet keeps a label.
                row.append((raw, column, column.label or "[image]"))
                continue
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

    from isis_report_lib.formatting import cell_style_dict, localized_label, match_row_rule, scale_fill

    currency_symbol = _currency_symbol(meta)
    wb = Workbook(write_only=True)
    _apply_workbook_properties(wb, meta)
    used: set[str] = set()
    table_names: set[str] = set()
    sparkline_sheets: dict[int, list[dict[str, Any]]] = {}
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
        is_native_spark = bool(options.get("native_sparklines"))
        spark_specs: list[dict[str, Any]] = []
        if is_native_spark:
            helper = len(table.columns)
            for index, column in enumerate(table.columns):
                if column.mask != "sparkline":
                    continue
                length = 0
                for record in table.rows:
                    value = record.get(column.key)
                    if isinstance(value, (list, tuple)):
                        length = max(length, len(value))
                if length:
                    spark_specs.append({"column": index, "first": helper, "length": length})
                    helper += length
        widths = [len(header) for header in headers]
        for row in _iter_rows(table):
            for index, (_raw, _column, value) in enumerate(row):
                widths[index] = max(widths[index], len(str(value if value is not None else "")))
        ws = new_sheet(table.key)
        sheet_index = len(wb.worksheets)
        for index, width in enumerate(widths):
            clamped = min(max(width + 2, 10), 50)
            ws.column_dimensions[get_column_letter(index + 1)].width = _explicit_width(table.columns[index], clamped)
        for spec in spark_specs:
            for helper in range(spec["first"], spec["first"] + spec["length"]):
                ws.column_dimensions[get_column_letter(helper + 1)].hidden = True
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
            _apply_print_footer(ws, meta)
        if meta.get("title"):
            ws.append([_write_cell(ws, meta["title"], font=title_font)])
        if meta.get("sub_title"):
            ws.append([_write_cell(ws, meta["sub_title"])])
        ws.append([_write_cell(ws, header, font=header_font, fill=header_fill, alignment=wrap) for header in headers])
        if not table.rows and table.note:
            ws.append([_write_cell(ws, table.note, font=note_font)])
        for pos, (record, row) in enumerate(zip(table.rows, _iter_rows(table), strict=True)):
            is_total = pos in table.total_rows
            record_style = match_row_rule(record, table.row_rules)
            cells = []
            series: dict[int, Any] = {}
            for index, (raw, column, value) in enumerate(row):
                cell = _write_cell(ws, value)
                if is_total:
                    cell.font = bold
                    cell.border = thin_top
                if record_style:
                    _apply_row_style(cell, record_style)
                style_cell(cell, raw, column)
                number_format = formats[index]
                if number_format and isinstance(value, (int, float)):
                    cell.number_format = number_format
                if is_total and options.get("totals_formula"):
                    formula = _native._subtotal_formula(column, index, header_row, pos)
                    if formula:
                        cell.value = formula
                if spark_specs and column.mask == "sparkline":
                    cell.value = None
                    series[index] = list(raw) if isinstance(raw, (list, tuple)) else []
                cell.alignment = wrap
                cells.append(cell)
            for spec in spark_specs:
                numbers = series.get(spec["column"], [])
                for position in range(spec["length"]):
                    cells.append(_write_cell(ws, numbers[position] if position < len(numbers) else None))
            ws.append(cells)
        _apply_data_bars(ws, header_row, table)
        for index, column in enumerate(table.columns):
            _add_validation(ws, header_row, column, index, len(table.rows))
        if spark_specs:
            groups = []
            for spec in spark_specs:
                groups.append(
                    {
                        "sheet": ws.title,
                        "kind": "line",
                        "color": "FF0A2F46",
                        "target_col": get_column_letter(spec["column"] + 1),
                        "source_first": get_column_letter(spec["first"] + 1),
                        "source_last": get_column_letter(spec["first"] + spec["length"]),
                        "first_row": header_row + 1,
                        "last_row": header_row + len(table.rows),
                    }
                )
            sparkline_sheets[sheet_index] = groups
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
                _write_cell(ws, localized_label(meta.get("locale"), "item"), font=header_font, fill=header_fill),
                _write_cell(ws, localized_label(meta.get("locale"), "value"), font=header_font, fill=header_fill),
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
                _write_cell(ws, localized_label(meta.get("locale"), "table"), font=header_font, fill=header_fill),
                _write_cell(ws, localized_label(meta.get("locale"), "ref"), font=header_font, fill=header_fill),
                _write_cell(ws, localized_label(meta.get("locale"), "note"), font=header_font, fill=header_fill),
            ]
        )
        for table_key, ref, text in note_rows:
            ws.append([table_key, ref, text])

    if sparkline_sheets:
        buffer = io.BytesIO()
        wb.save(buffer)
        stream.write(inject_sparklines(buffer.getvalue(), sparkline_sheets))
    else:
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
    _apply_workbook_properties(wb, meta)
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

    from isis_report_lib.formatting import cell_style_dict, field_text, localized_label, match_row_rule, scale_fill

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
            if options.get("merge_title") and len(table.columns) > 1:
                ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=len(table.columns))
            row_idx += 1
        if meta.get("sub_title"):
            ws.cell(row=row_idx, column=1, value=meta["sub_title"])
            if options.get("merge_title") and len(table.columns) > 1:
                ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=len(table.columns))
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
            _apply_print_footer(ws, meta)
        if not table.rows and table.note:
            row_idx += 1
            cell = ws.cell(row=row_idx, column=1, value=table.note)
            cell.font = note_font
            if widths:
                widths[0] = max(widths[0], len(table.note))
        for pos, record in enumerate(table.rows):
            row_idx += 1
            is_total = pos in table.total_rows
            record_style = match_row_rule(record, table.row_rules)
            for col, column in enumerate(table.columns, start=1):
                raw = record.get(column.key)
                mapped = field_text(raw, column.field)
                value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
                value = _guard_formula(value, raw)
                cell = ws.cell(row=row_idx, column=col, value=value)
                if is_total:
                    cell.font = bold
                    cell.border = thin_top
                if record_style:
                    _apply_row_style(cell, record_style)
                apply_cell_style(cell, raw, column)
                number_format = _number_format(column.mask, currency_symbol)
                if number_format and isinstance(value, (int, float)):
                    cell.number_format = number_format
                if is_total and options.get("totals_formula"):
                    formula = _native._subtotal_formula(column, col - 1, header_row, pos)
                    if formula:
                        cell.value = formula
                cell.alignment = wrap
                widths[col - 1] = max(widths[col - 1], len(str(value if value is not None else "")))
        for col, width in enumerate(widths, start=1):
            clamped = min(max(width + 2, 10), 50)
            letter = ws.cell(row=header_row, column=col).column_letter
            ws.column_dimensions[letter].width = _explicit_width(table.columns[col - 1], clamped)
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
            if options.get("merge_title"):
                ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=2)
            row_idx += 1
        ws.cell(row=row_idx, column=1, value=localized_label(meta.get("locale"), "item")).font = header_font
        ws.cell(row=row_idx, column=1).fill = header_fill
        ws.cell(row=row_idx, column=2, value=localized_label(meta.get("locale"), "value")).font = header_font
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
        ws.cell(row=1, column=1, value=localized_label(meta.get("locale"), "table")).font = header_font
        ws.cell(row=1, column=1).fill = header_fill
        ws.cell(row=1, column=2, value=localized_label(meta.get("locale"), "ref")).font = header_font
        ws.cell(row=1, column=2).fill = header_fill
        ws.cell(row=1, column=3, value=localized_label(meta.get("locale"), "note")).font = header_font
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

    buffer = io.BytesIO()
    write_workbook(tables, summaries, meta, buffer, options)
    return buffer.getvalue()

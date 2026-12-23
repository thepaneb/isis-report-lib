"""Optional native XLSX core bridge (isis-report-core)."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

from isis_report_lib.exporting.values import (
    _column_label,
    _currency_symbol,
    _document_properties,
    _guard_formula,
    _native_value,
    _number_format,
)
from isis_report_lib.exporting.xlsx.print_setup import footer_text
from isis_report_lib.exporting.xlsx.styles import _sheet_name
from isis_report_lib.models import Column, Table

_SUBTOTAL_CODES = {"sum": 109, "avg": 101, "count": 103, "min": 105, "max": 104}


def _native_number_format(column: Column, records: list[dict[str, Any]], currency_symbol: str | None) -> str | None:
    """Excel number format for a column (dates get a display format)."""
    number_format = _number_format(column.mask, currency_symbol)
    if column.mask == "date":
        has_datetime = any(isinstance(record.get(column.key), datetime.datetime) for record in records)
        return "yyyy-mm-dd h:mm:ss" if has_datetime else (number_format or "yyyy-mm-dd")
    return number_format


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
    if options.get("excel_table") or options.get("totals_formula") or options.get("merge_title") or options.get("native_sparklines"):
        return True
    return any(column.field.get("validation") for table in tables for column in table.columns)


def needs_random_access(tables: list[Table]) -> bool:
    """True when a table needs openpyxl's random-access worksheet (charts, spanners)."""
    return any(table.chart or any(column.field.get("spanner") for column in table.columns) for table in tables)


@dataclass(frozen=True)
class NativeXlsxCapabilities:
    workbook_properties: bool = False
    cell_styles: bool = False
    date_cells: bool = False
    data_bars: bool = False
    width_specs: bool = False
    spanners: bool = False
    print_footer: bool = False


def _native_xlsx() -> Any:
    """Return the optional native XLSX writer, or ``None`` when it is not built."""
    try:
        import importlib

        return importlib.import_module("isis_report_core")
    except ImportError:
        return None


def capabilities(native: Any) -> NativeXlsxCapabilities:
    """Report the capabilities exposed by the native XLSX core."""
    return NativeXlsxCapabilities(
        workbook_properties=bool(getattr(native, "supports_workbook_properties", False)),
        cell_styles=bool(getattr(native, "supports_cell_styles", False)),
        date_cells=bool(getattr(native, "supports_date_cells", False)),
        data_bars=bool(getattr(native, "supports_data_bars", False)),
        width_specs=bool(getattr(native, "supports_width_specs", False)),
        spanners=bool(getattr(native, "supports_spanners", False)),
        print_footer=bool(getattr(native, "supports_print_footer", False)),
    )


def try_render_native(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any],
    options: dict[str, Any],
) -> bytes | None:
    """Render with the native core when available and supported, else ``None``."""
    native = _native_xlsx()
    if native is None or _native_unsupported(tables, options):
        return None
    return _native_workbook(native, tables, summaries, meta)


def _native_workbook(
    native: Any,
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any],
) -> bytes | None:
    """Write the workbook with the native core, or return ``None`` to fall back.

    The fast path covers the common table case: conditional cell styles (cell
    rules and color scales) are passed as a style palette plus per-cell
    overrides. It falls back for charts, data bars, spanners, explicit widths,
    date values, empty-table notes, validations, Excel tables and total
    formulas, and for location-based ``meta.style``.
    """
    from isis_report_lib.formatting import cell_style_dict, field_text, localized_label, match_row_rule, scale_fill

    caps = capabilities(native)

    if not tables and not summaries:
        return None
    if meta.get("style"):
        # Location-based styling lives in the openpyxl writer.
        return None
    footer = footer_text(meta)
    if footer and not caps.print_footer:
        # Older cores cannot write print footers; keep the openpyxl output.
        return None
    if (meta.get("theme_tokens") or {}).get("brand_color"):
        # A theme's header color has no slot in the Rust spec yet.
        return None
    properties = _document_properties(meta)
    if properties and not caps.workbook_properties:
        # Older cores cannot write core properties; keep the metadata exact.
        return None

    supports_styles = caps.cell_styles
    supports_dates = caps.date_cells
    supports_data_bars = caps.data_bars
    supports_widths = caps.width_specs
    supports_spanners = caps.spanners
    currency_symbol = _currency_symbol(meta)
    used: set[str] = set()
    sheets: list[dict[str, Any]] = []
    for table in tables:
        if table.chart or (not table.rows and table.note):
            return None
        for column in table.columns:
            field_def = column.field if isinstance(column.field, dict) else {}
            if field_def.get("spanner") and not supports_spanners:
                return None
            if field_def.get("width") and not supports_widths:
                return None
            if not supports_styles and (column.rules or field_def.get("color_scale")):
                return None
            if field_def.get("data_bar") and not supports_data_bars:
                return None
        rows: list[list[Any]] = []
        palette: dict[tuple[Any, Any, bool, bool], int] = {}
        overrides: list[list[int]] = []
        for row_index, record in enumerate(table.rows):
            is_total = row_index in table.total_rows
            record_style = match_row_rule(record, table.row_rules)
            row: list[Any] = []
            for col_index, column in enumerate(table.columns):
                raw = record.get(column.key)
                value: Any
                if isinstance(column.field, dict) and column.field.get("image"):
                    # Data-URI images are embedded in HTML only; the sheet keeps a label.
                    value = column.label or "[image]"
                else:
                    mapped = field_text(raw, column.field)
                    value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
                    value = _guard_formula(value, raw)
                if value is not None and not isinstance(value, (bool, int, float, str, datetime.date)):
                    return None
                if isinstance(value, datetime.date) and not supports_dates:
                    return None
                style = cell_style_dict(raw, {"cell_rules": column.rules})
                entry = (
                    style.get("color") or record_style.get("color"),
                    style.get("background") or scale_fill(raw, column.field) or record_style.get("background"),
                    bool(style.get("bold", record_style.get("bold", is_total))),
                    bool(style.get("italic", record_style.get("italic", False))),
                )
                if entry != (None, None, is_total, False):
                    index = palette.get(entry)
                    if index is None:
                        index = palette[entry] = len(palette)
                    overrides.append([row_index, col_index, index])
                row.append(value)
            rows.append(row)
        data_bars: list[list[Any]] = []
        for col_index, column in enumerate(table.columns):
            field_def = column.field if isinstance(column.field, dict) else {}
            if field_def.get("data_bar") is not True or not rows:
                continue
            numbers = []
            for record in table.rows:
                cell = record.get(column.key)
                if isinstance(cell, (int, float)) and not isinstance(cell, bool):
                    numbers.append(float(cell))
            if not numbers or min(numbers) >= max(numbers):
                continue
            data_bars.append([col_index, 0, len(rows) - 1, min(numbers), max(numbers)])
        sheets.append(
            {
                "name": _sheet_name(table.key, used),
                "title": meta.get("title"),
                "sub_title": meta.get("sub_title"),
                "header": [_column_label(column) for column in table.columns],
                "rows": rows,
                "total_rows": [index in table.total_rows for index in range(len(rows))],
                "number_formats": [_native_number_format(column, table.rows, currency_symbol) for column in table.columns],
                "cell_styles": [{"color": key[0], "background": key[1], "bold": key[2], "italic": key[3]} for key in palette],
                "style_overrides": overrides,
                "data_bars": data_bars,
                "repeat_header": True,
                "freeze_header": True,
                "auto_filter": True,
                "width_mins": [10] * len(table.columns),
                "width_maxes": [50] * len(table.columns),
                "width_specs": [column.field.get("width") if isinstance(column.field, dict) else None for column in table.columns],
                "spanners": [
                    [index, column.field["spanner_span"], column.field["spanner"]]
                    for index, column in enumerate(table.columns)
                    if isinstance(column.field, dict) and column.field.get("spanner_span")
                ],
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
                "header": [localized_label(meta.get("locale"), "item"), localized_label(meta.get("locale"), "value")],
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
                "header": [
                    localized_label(meta.get("locale"), "table"),
                    localized_label(meta.get("locale"), "ref"),
                    localized_label(meta.get("locale"), "note"),
                ],
                "rows": [[key, ref, text] for key, ref, text in note_rows],
                "width_mins": [5, 3, 4],
                "width_maxes": [40, 12, 80],
            }
        )
    if footer:
        # The resolved footer applies to every sheet (tables, Summary and Notes).
        for sheet in sheets:
            sheet["footer"] = footer
    try:
        if properties:
            return native.write_workbook(sheets, properties)
        return native.write_workbook(sheets)
    except ValueError:
        # Unsupported value/format at the boundary: keep the openpyxl output.
        return None

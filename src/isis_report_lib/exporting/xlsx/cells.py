"""Cell and row helpers for XLSX writers."""

from __future__ import annotations

from typing import Any

from isis_report_lib.exporting.values import _guard_formula, _native_value
from isis_report_lib.formatting import field_text
from isis_report_lib.models import Column, Table


def write_cell(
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
    if number_format is not None:
        cell.number_format = number_format
    if alignment is not None:
        cell.alignment = alignment
    return cell


def iter_rows(table: Table):
    """Yield each row as ``[(raw, column, value), ...]`` with coercion and formula guard."""
    for record in table.rows:
        row: list[tuple[Any, Column, Any]] = []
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

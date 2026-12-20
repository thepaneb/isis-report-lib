"""CSV writer."""

from __future__ import annotations

import io
from functools import partial
from typing import Any, TypedDict

from isis_report_lib.exporting.values import _column_label, _guard_formula
from isis_report_lib.models import Column, Table


def write_csv(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    stream: Any = None,
    delimiter: str = ",",
) -> None:
    """Write tables + summary as CSV text to ``stream`` (locale-formatted values)."""
    import csv as csv_module

    from isis_report_lib.formatting import format_value

    if stream is None:
        raise ValueError("write_csv requires a text stream")
    meta = meta or {}
    fmt = partial(format_value, locale=meta.get("locale", "pt-BR"), currency=meta.get("currency"))
    writer = csv_module.writer(stream, delimiter=delimiter, lineterminator="\n")
    if meta.get("title"):
        writer.writerow([f"# {meta['title']}"])
    if meta.get("source_note"):
        writer.writerow([f"# [source] {meta['source_note']}"])
    for table in tables:
        writer.writerow([f"# table: {table.key}"])
        writer.writerow([_column_label(c) for c in table.columns])
        if not table.rows and table.note:
            writer.writerow([f"# {table.note}"])
        for row in table.rows:
            writer.writerow([_guard_formula(_cell_text(row, c, fmt), row.get(c.key)) for c in table.columns])
        for ref, text in table.notes:
            writer.writerow([f"# [{ref}] {text}"])
    if summaries:
        writer.writerow(["# summary"])
        writer.writerow(["Item", "Value"])
        for label, value, mask in summaries:
            writer.writerow([label, _guard_formula(fmt(value, mask), value)])


def render_csv(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    delimiter: str = ",",
) -> str:
    """Render tables + summary as CSV text (locale-formatted values)."""

    out = io.StringIO()
    write_csv(tables, summaries, meta, out, delimiter)
    return out.getvalue()


def _cell_text(row: dict[str, Any], column: Column, fmt: Any) -> str:
    """Render one CSV cell (SVG sparklines become block art)."""
    from isis_report_lib.formatting import sparkline_text

    if isinstance(column.field, dict) and column.field.get("image"):
        # Data-URI images are embedded in HTML only; the text export keeps a label.
        return column.label or "[image]"
    if column.mask == "sparkline":
        return sparkline_text(row.get(column.key))
    return fmt(row.get(column.key), column.mask, field=column.field)


class CsvOptions(TypedDict, total=False):
    """Options for CSV output (``generate_csv(payload, **options)``).

    ``delimiter`` is the field separator and ``bom`` prepends a UTF-8 BOM.
    """

    delimiter: str
    bom: bool

"""Word (DOCX) export through the optional python-docx dependency."""

from __future__ import annotations

from typing import Any

from isis_report_lib.exporting.values import _column_label, _guard_formula
from isis_report_lib.models import Table


def _require_docx():
    """Import python-docx lazily so it stays an optional dependency."""
    try:
        import docx
    except ImportError as e:
        raise ImportError("DOCX export requires the 'docx' extra: pip install isis-report-lib[docx]") from e
    return docx


def write_docx(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    stream: Any = None,
) -> None:
    """Write tables + summary as a Word document to ``stream``."""
    if stream is None:
        raise ValueError("write_docx requires a binary stream")
    docx = _require_docx()
    from functools import partial

    from isis_report_lib.exporting.csv import _cell_text
    from isis_report_lib.formatting import format_value, localized_label

    meta = meta or {}
    locale = meta.get("locale")
    fmt = partial(format_value, locale=locale or "pt-BR", currency=meta.get("currency"))
    document = docx.Document()
    if meta.get("title"):
        document.add_heading(str(meta["title"]), level=0)
    if meta.get("sub_title"):
        document.add_paragraph(str(meta["sub_title"]))
    if meta.get("source_note"):
        document.add_paragraph(f"[source] {meta['source_note']}")
    for table in tables:
        document.add_heading(str(table.key), level=2)
        if table.columns:
            sheet = document.add_table(rows=1, cols=len(table.columns))
            sheet.style = "Light Grid Accent 1"
            for index, column in enumerate(table.columns):
                sheet.rows[0].cells[index].text = _column_label(column)
            for position, record in enumerate(table.rows):
                cells = sheet.add_row().cells
                is_total = position in table.total_rows
                for index, column in enumerate(table.columns):
                    text = _guard_formula(_cell_text(record, column, fmt), record.get(column.key))
                    cells[index].text = str(text)
                    if is_total:
                        for paragraph in cells[index].paragraphs:
                            for run in paragraph.runs:
                                run.bold = True
        if not table.rows and table.note:
            document.add_paragraph(str(table.note))
        for ref, text in table.notes:
            document.add_paragraph(f"[{ref}] {text}")
    if summaries:
        document.add_heading(localized_label(locale, "summary"), level=2)
        sheet = document.add_table(rows=1, cols=2)
        sheet.style = "Light Grid Accent 1"
        sheet.rows[0].cells[0].text = localized_label(locale, "item")
        sheet.rows[0].cells[1].text = localized_label(locale, "value")
        for label, value, mask in summaries:
            cells = sheet.add_row().cells
            cells[0].text = str(label)
            cells[1].text = str(fmt(value, mask))
    document.save(stream)

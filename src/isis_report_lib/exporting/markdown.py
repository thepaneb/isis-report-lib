"""Markdown writer (GitHub-flavored tables)."""

from __future__ import annotations

from typing import Any

from isis_report_lib.exporting.values import _column_label, _guard_formula
from isis_report_lib.models import Table


def _md_cell(value: Any) -> str:
    """Escape one Markdown table cell (pipes, backslashes and line breaks)."""
    text = "" if value is None else str(value)
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _md_row(values: list[Any]) -> str:
    return "| " + " | ".join(_md_cell(value) for value in values) + " |"


def render_markdown(tables: list[Table], summaries: list[tuple[str, Any, str]], meta: dict[str, Any] | None = None) -> str:
    """Render tables + summary as GitHub-flavored Markdown."""

    from isis_report_lib.exporting.csv import _cell_text, _column_formatter
    from isis_report_lib.formatting import make_column_formatter

    meta = meta or {}
    locale = meta.get("locale", "pt-BR")
    currency = meta.get("currency")
    lines: list[str] = []
    if meta.get("title"):
        lines += [f"# {meta['title']}", ""]
    if meta.get("sub_title"):
        lines += [f"_{meta['sub_title']}_", ""]
    if meta.get("source_note"):
        lines += [f"> {meta['source_note']}", ""]
    for table in tables:
        lines += [f"## {table.key}", ""]
        if table.columns:
            lines.append(_md_row([_column_label(column) for column in table.columns]))
            lines.append("|" + "|".join(" --- " for _ in table.columns) + "|")
            formatters = [_column_formatter(column, locale, currency) for column in table.columns]
            for row in table.rows:
                lines.append(
                    _md_row(
                        [
                            _guard_formula(_cell_text(row, column, formatter), row.get(column.key))
                            for column, formatter in zip(table.columns, formatters, strict=True)
                        ]
                    )
                )
        if not table.rows and table.note:
            lines.append(f"_{table.note}_")
        for ref, text in table.notes:
            lines.append(f"[{ref}] {text}")
        lines.append("")
    if summaries:
        lines += ["## Summary", ""]
        for label, value, mask in summaries:
            lines.append(f"- **{label}**: {make_column_formatter(mask, None, locale, currency)(value)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"

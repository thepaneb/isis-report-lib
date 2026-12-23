"""Workbook print setup and footer helpers for XLSX exports."""

from __future__ import annotations

from typing import Any

from isis_report_lib.exporting.values import _document_properties


def footer_text(meta: dict[str, Any]) -> str | None:
    """Return normalized footer text for Excel print footers."""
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


def apply_print_footer(ws: Any, meta: dict[str, Any]) -> None:
    """Apply the resolved footer to a worksheet print footer.

    Only the odd footer is written: the even footer is ignored by Excel unless
    "different odd & even pages" is enabled, which the writer never sets. The
    native XLSX core has the same single-footer model.
    """
    text = footer_text(meta)
    if not text:
        return
    # Excel header/footer sections use &L/&C/&R markers; escape literal ampersands.
    ws.oddFooter.center.text = text.replace("&", "&&")


def apply_workbook_properties(wb: Any, meta: dict[str, Any]) -> None:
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

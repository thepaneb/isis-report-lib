"""Value helpers shared by the CSV and XLSX writers."""

from __future__ import annotations

import datetime
from typing import Any

from isis_report_lib.exporting.tables import _column_mark
from isis_report_lib.models import Column


def _document_properties(meta: dict[str, Any]) -> dict[str, str]:
    """Office document properties derived from ``meta`` (empty values omitted).

    ``title``, ``sub_title`` (subject), ``company`` (author/creator),
    ``source_note`` (description/comments) and ``locale`` (language).
    """
    properties: dict[str, str] = {}
    for key, source in (
        ("title", "title"),
        ("subject", "sub_title"),
        ("author", "company"),
        ("description", "source_note"),
        ("language", "locale"),
    ):
        value = meta.get(source)
        if isinstance(value, str) and value.strip():
            properties[key] = value
    return properties


def _column_label(column: Column) -> str:
    """Header label with footnote mark suffix ("" when none)."""
    mark = _column_mark(column)
    return f"{column.label} [{mark}]" if mark else column.label


def _guard_formula(value: Any, raw: Any) -> Any:
    """Neutralize spreadsheet formula injection (OWASP CSV Injection).

    A text cell starting with ``= + - @`` (or tab/CR) is evaluated as a
    formula by Excel/Sheets. Prefixing with ``'`` forces text display
    (hidden by Excel, visible in plain-text readers). Numeric raw values are
    never touched, so negative numbers keep rendering as-is.
    """
    if isinstance(value, str) and not isinstance(raw, (int, float)) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _native_value(value: Any, mask: str) -> Any:
    """Convert to an Excel-native value (numbers/dates stay numeric)."""
    if value is None:
        return None
    if mask == "sparkline":
        from isis_report_lib.formatting import sparkline_text

        return sparkline_text(value)
    if mask == "bool":
        if isinstance(value, str):
            return "Yes" if value.strip().lower() in {"true", "yes", "y", "1"} else "No"
        return "Yes" if value else "No"
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value
    if mask == "int":
        try:
            return int(value)
        except (ValueError, TypeError):
            return value
    if mask in ("float", "percent", "currency"):
        try:
            return float(value)
        except (ValueError, TypeError):
            return value
    return value


def _number_format(mask: str, currency_symbol: str | None = None) -> str | None:
    if mask == "int":
        return "#,##0"
    if mask == "float":
        return "#,##0.00"
    if mask == "percent":
        return "0.00%"
    if mask == "currency":
        return f'"{currency_symbol or "$"}"#,##0.00'
    if mask == "date":
        return "yyyy-mm-dd"
    return None


def _currency_symbol(meta: dict[str, Any]) -> str:
    from isis_report_lib.formatting import default_currency, normalize_locale

    try:
        locale = normalize_locale(meta.get("locale", "pt-BR"))
    except ValueError:
        return "$"
    code = meta.get("currency") or default_currency(locale)
    try:
        from babel.numbers import get_currency_symbol

        return get_currency_symbol(code, locale=locale)
    except Exception:  # noqa: BLE001 - fall back to a plain dollar sign
        return "$"

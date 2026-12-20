"""XLSX writer options and reproducible-output helpers."""

from __future__ import annotations

import zipfile
from io import BytesIO
from typing import Any, TypedDict


class XlsxOptions(TypedDict, total=False):
    """Options for the XLSX writer.

    ``excel_table`` wraps every data table in an Excel table (ListObject with
    its own filter and structured reference); ``totals_formula`` writes live
    ``SUBTOTAL`` formulas in total rows; ``merge_title`` merges the title and
    subtitle across the table columns (it forces the random-access writer);
    ``reproducible`` rewrites the zip with fixed timestamps and document dates
    for byte-stable output; ``native_sparklines`` writes real Excel sparklines
    (x14 extension) for ``sparkline`` columns.
    """

    excel_table: bool
    totals_formula: bool
    merge_title: bool
    reproducible: bool
    native_sparklines: bool


_XLSX_OPTION_KEYS = {"excel_table", "totals_formula", "reproducible", "merge_title", "native_sparklines"}


def _make_reproducible(data: bytes) -> bytes:
    """Rewrite an XLSX zip with fixed entry timestamps and document dates."""
    import re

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
        raise ExportError("XLSX options must be an object", field="xlsx_options")
    unknown = set(options) - _XLSX_OPTION_KEYS
    if unknown:
        raise ExportError(f"Unsupported XLSX options: {', '.join(sorted(unknown))}", field=f"xlsx_options.{sorted(unknown)[0]}")
    for key in _XLSX_OPTION_KEYS:
        if key in options and not isinstance(options[key], bool):
            raise ExportError(f"XLSX {key} must be a boolean", field=f"xlsx_options.{key}")
    return dict(options)

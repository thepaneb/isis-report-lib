"""Native Excel sparklines (the x14 extension) injected into the XLSX package.

openpyxl cannot write sparklines, so the data is written into hidden helper
columns and the ``x14:sparklineGroups`` extension is injected into the sheet XML
after saving. Excel reads the extension; other readers simply ignore it and show
the empty cell.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any
from xml.sax.saxutils import escape

_SPARKLINE_URI = "{05C60535-1F16-4fd2-B633-F4F36F0B64E0}"
_SHEET_RE = re.compile(r"^xl/worksheets/sheet(\d+)\.xml$")
_PLAIN_SHEET_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")


def _sheet_ref(name: str) -> str:
    """Quote a sheet name for a formula reference when needed."""
    if _PLAIN_SHEET_RE.match(name):
        return name
    return "'" + name.replace("'", "''") + "'"


def sparkline_ext(groups: list[dict[str, Any]]) -> bytes:
    """The ``<ext>`` element holding one sheet's sparkline groups.

    Each group has ``sheet``, ``kind`` (line/bar), ``color`` (AARRGGBB),
    ``target_col``, ``source_first``/``source_last`` (column letters) and the
    ``first_row``/``last_row`` range.
    """
    parts = [
        f'<ext uri="{_SPARKLINE_URI}" xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">',
        '<x14:sparklineGroups xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">',
    ]
    for group in groups:
        kind = "bar" if group.get("kind") == "bar" else "line"
        sheet = _sheet_ref(str(group["sheet"]))
        parts.append(f'<x14:sparklineGroup type="{kind}" displayEmptyCellsAs="gap">')
        parts.append(f'<x14:colorSeries rgb="{escape(str(group["color"]))}"/>')
        parts.append("<x14:sparklines>")
        for row in range(int(group["first_row"]), int(group["last_row"]) + 1):
            source = f"{sheet}!{group['source_first']}{row}:{group['source_last']}{row}"
            target = f"{group['target_col']}{row}"
            parts.append(f"<x14:sparkline><xm:f>{escape(source)}</xm:f><xm:sqref>{target}</xm:sqref></x14:sparkline>")
        parts.append("</x14:sparklines></x14:sparklineGroup>")
    parts.append("</x14:sparklineGroups></ext>")
    return "".join(parts).encode("utf-8")


def inject_sparklines(data: bytes, groups_by_sheet: dict[int, list[dict[str, Any]]]) -> bytes:
    """Rewrite the XLSX zip adding the sparkline extension to the given sheets.

    ``groups_by_sheet`` maps the 1-based sheet index (creation order) to its
    groups; sheets without entries are left untouched.
    """
    if not groups_by_sheet:
        return data
    source = zipfile.ZipFile(io.BytesIO(data))
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            content = source.read(info.filename)
            match = _SHEET_RE.match(info.filename)
            if match is not None:
                groups = groups_by_sheet.get(int(match.group(1)))
                if groups:
                    block = sparkline_ext(groups)
                    if b"</extLst>" in content:
                        content = content.replace(b"</extLst>", block + b"</extLst>", 1)
                    else:
                        content = content.replace(b"</worksheet>", b"<extLst>" + block + b"</extLst></worksheet>", 1)
            entry = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = info.external_attr
            target.writestr(entry, content)
    source.close()
    return output.getvalue()

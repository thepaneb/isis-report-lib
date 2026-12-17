"""Optional barcode/QR helpers (the ``[barcode]`` extra, backed by segno)."""

from __future__ import annotations

import re
from typing import Any

_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$|^[a-zA-Z]+$")


def qr_code(
    value: Any,
    scale: int = 4,
    border: int = 2,
    dark: str = "#0A2F46",
    light: str = "#ffffff",
    error: str = "m",
) -> str:
    """Return a QR code for ``value`` as an inline SVG string.

    ``error`` is the error-correction level (``l``/``m``/``q``/``h``), ``scale``
    the pixel size of each module and ``border`` the quiet zone in modules.
    Requires the optional ``[barcode]`` extra (segno). The result is a plain
    string: emit it unescaped in your own template (``{{ qr | safe }}``) or save
    it as an SVG file.
    """
    try:
        import segno
    except ImportError as e:
        raise ImportError("QR codes require the 'barcode' extra: pip install isis-report-lib[barcode]") from e
    if isinstance(scale, bool) or not isinstance(scale, int) or scale < 1:
        raise ValueError(f"Invalid QR scale (must be a positive integer): {scale!r}")
    if isinstance(border, bool) or not isinstance(border, int) or border < 0:
        raise ValueError(f"Invalid QR border (must be a non-negative integer): {border!r}")
    if error not in ("l", "m", "q", "h"):
        raise ValueError(f"Invalid QR error level (expected l|m|q|h): {error!r}")
    for label, color in (("dark", dark), ("light", light)):
        if not isinstance(color, str) or not _COLOR_RE.match(color):
            raise ValueError(f"Invalid QR {label} color: {color!r}")
    code = segno.make(str(value), error=error)
    return code.svg_inline(scale=scale, border=border, dark=dark, light=light)

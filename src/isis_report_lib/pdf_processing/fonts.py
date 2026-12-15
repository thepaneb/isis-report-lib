"""Font audit: which fonts a PDF uses and whether they are embedded."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from isis_report_lib.pdf_processing.common import _open_pdf_reader


@dataclass(frozen=True)
class FontAudit:
    """One embedded font found in a PDF."""

    name: str
    font_type: str
    embedded: bool


def _font_is_embedded(font: Any) -> bool:
    descriptor = font.get("/FontDescriptor")
    if descriptor is not None:
        descriptor = descriptor.get_object()
        if any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3")):
            return True
    descendants = font.get("/DescendantFonts")
    if descendants:
        for descendant in descendants:
            child = descendant.get_object()
            child_descriptor = child.get("/FontDescriptor")
            if child_descriptor is not None and any(
                key in child_descriptor.get_object() for key in ("/FontFile", "/FontFile2", "/FontFile3")
            ):
                return True
    return False


def audit_pdf_fonts(pdf_bytes: bytes, *, password: str | None = None) -> list[FontAudit]:
    """List the fonts used by ``pdf_bytes`` and whether each one is embedded.

    Encrypted PDFs are decrypted in memory with ``password`` (user or owner);
    permission-only PDFs open without one. The password is never logged.
    """
    reader, _ = _open_pdf_reader(pdf_bytes, password)
    seen: dict[tuple[str, str], FontAudit] = {}
    for page in reader.pages:
        resources = page.get("/Resources")
        if resources is None:
            continue
        fonts = resources.get_object().get("/Font")
        if fonts is None:
            continue
        for ref in fonts.values():
            font = ref.get_object()
            name = str(font.get("/BaseFont", "?"))
            font_type = str(font.get("/Subtype", "?"))
            seen[(name, font_type)] = FontAudit(name=name, font_type=font_type, embedded=_font_is_embedded(font))
    return [seen[key] for key in sorted(seen)]

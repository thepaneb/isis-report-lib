"""Shared constants and low-level helpers for PDF post-processing."""

from __future__ import annotations

import io
from typing import Any

_MAX_ATTACHMENT_BYTES = 64 * 1024 * 1024


_PDF_ATTACHMENT_MAX_COUNT = 1024


_MAX_NAME_TREE_DEPTH = 32


_MAX_PASSWORD_BYTES = 127


# profile -> (pdfaid part, pdfaid conformance)
_PDF_A_PROFILES = {
    "1a": ("1", "A"),
    "1b": ("1", "B"),
    "2a": ("2", "A"),
    "2b": ("2", "B"),
    "2u": ("2", "U"),
    "3a": ("3", "A"),
    "3b": ("3", "B"),
    "3u": ("3", "U"),
    "4": ("4", None),
    "4e": ("4", "E"),
    "4f": ("4", "F"),
}


_PDF_A_VALUES = set(_PDF_A_PROFILES)


_PDF_A4_VALUES = {"4", "4e", "4f"}


_MAX_STRUCTURE_DEPTH = 256


def _pypdf():
    try:
        import pypdf
    except ImportError as exc:  # pragma: no cover - exercised when the extra is absent
        raise ImportError("PDF metadata/font audit requires the 'pdf' extra: pip install isis-report-lib[pdf]") from exc
    return pypdf


def _add_object(writer: Any, obj: Any) -> Any:
    """Add an indirect object and return its reference.

    pypdf has no public equivalent of ``PdfWriter._add_object``; this helper is
    the single place that depends on it.
    """
    return writer._add_object(obj)


def _resolve(writer: Any, obj: Any) -> Any:
    """Dereference an indirect object (writers keep the same object identity)."""
    from pypdf.generic import IndirectObject

    return obj.get_object() if isinstance(obj, IndirectObject) else obj


def _mark(seen: set, ref: Any) -> bool:
    """Record ``ref`` and return False when it was already visited."""
    from pypdf.generic import IndirectObject

    if not isinstance(ref, IndirectObject):
        return True
    key = (ref.idnum, ref.generation)
    if key in seen:
        return False
    seen.add(key)
    return True


def _open_pdf_reader(pdf_bytes: bytes, password: str | None) -> tuple[Any, bool]:
    """Return ``(reader, was_encrypted)`` for ``pdf_bytes``, decrypting when needed."""
    if password is not None and not isinstance(password, str):
        raise ValueError("PDF password must be a string")
    pypdf = _pypdf()
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    if not reader.is_encrypted:
        return reader, False
    if password is None:
        # Permission-only PDFs open with the empty user password; anything else
        # needs an explicit password.
        if reader.decrypt(""):
            return reader, True
        raise ValueError("PDF is encrypted; pass password= to read it")
    if not reader.decrypt(password):
        raise ValueError("Incorrect PDF password")
    return reader, True


def _pdf_text(value: Any) -> str:
    """Decode a PDF text string (str, UTF-16 with BOM or raw bytes)."""
    if isinstance(value, str):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        data = bytes(value)
        if data.startswith(b"\xfe\xff"):
            return data[2:].decode("utf-16-be", errors="replace")
        if data.startswith(b"\xff\xfe"):
            return data[2:].decode("utf-16-le", errors="replace")
        return data.decode("utf-8", errors="replace")
    return str(value)

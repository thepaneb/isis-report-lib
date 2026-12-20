"""Embedded-file writing, listing and extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from isis_report_lib.errors import PdfOptionError
from isis_report_lib.pdf_processing.common import (
    _MAX_ATTACHMENT_BYTES,
    _MAX_NAME_TREE_DEPTH,
    _PDF_ATTACHMENT_MAX_COUNT,
    _open_pdf_reader,
    _pdf_text,
    _resolve,
)

_ATTACHMENT_RELATIONSHIPS = {
    "data": "Data",
    "source": "Source",
    "alternative": "Alternative",
    "supplement": "Supplement",
    "encryptedpayload": "EncryptedPayload",
    "formdata": "FormData",
    "schema": "Schema",
}


def _normalize_attachments(attachments: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if attachments is None:
        return []
    if not isinstance(attachments, list):
        raise PdfOptionError("PDF attachments must be a list", field="attachments")
    allowed = {"name", "data", "mime_type", "description", "relationship"}
    names: set[str] = set()
    total = 0
    specs: list[dict[str, Any]] = []
    for index, item in enumerate(attachments):
        base = f"attachments.{index}"
        if not isinstance(item, dict):
            raise PdfOptionError("Each PDF attachment must be an object", field=base)
        unknown = set(item) - allowed
        if unknown:
            raise PdfOptionError(
                f"Unsupported PDF attachment keys: {', '.join(sorted(unknown))}",
                field=f"{base}.{sorted(unknown)[0]}",
            )
        name = item.get("name")
        data = item.get("data")
        if not isinstance(name, str) or not name.strip() or "\x00" in name:
            raise PdfOptionError("PDF attachment name must be a non-empty string without NUL", field=f"{base}.name")
        if name in names:
            raise PdfOptionError(f"Duplicate PDF attachment name: {name!r}", field=f"{base}.name")
        if not isinstance(data, (bytes, bytearray)):
            raise PdfOptionError(f"PDF attachment {name!r} data must be bytes", field=f"{base}.data")
        mime_type = item.get("mime_type", "application/octet-stream")
        if not isinstance(mime_type, str) or not mime_type.strip():
            raise PdfOptionError(
                f"PDF attachment {name!r} mime_type must be a non-empty string",
                field=f"{base}.mime_type",
            )
        description = item.get("description", "")
        if not isinstance(description, str):
            raise PdfOptionError(f"PDF attachment {name!r} description must be a string", field=f"{base}.description")
        relationship = item.get("relationship", "Data")
        normalized = _ATTACHMENT_RELATIONSHIPS.get(relationship.lower()) if isinstance(relationship, str) else None
        if normalized is None:
            raise PdfOptionError(
                f"PDF attachment {name!r} relationship must be one of {sorted(_ATTACHMENT_RELATIONSHIPS.values())}",
                field=f"{base}.relationship",
            )
        total += len(data)
        if total > _MAX_ATTACHMENT_BYTES:
            raise PdfOptionError(f"PDF attachments exceed {_MAX_ATTACHMENT_BYTES} bytes", field="attachments")
        names.add(name)
        specs.append(
            {
                "name": name,
                "data": bytes(data),
                "mime_type": mime_type,
                "description": description,
                "relationship": normalized,
            }
        )
    return specs


@dataclass(frozen=True)
class PdfAttachmentInfo:
    """Metadata for one embedded file, without its bytes."""

    name: str
    mime_type: str
    size: int
    description: str | None = None
    relationship: str | None = None


def _collect_name_tree(reader: Any, node: Any, entries: list[tuple[str, Any]], depth: int) -> None:
    from pypdf.generic import ArrayObject, DictionaryObject

    if depth > _MAX_NAME_TREE_DEPTH:
        raise ValueError("embedded-file name tree is too deep")
    if not isinstance(node, DictionaryObject):
        return
    names = node.get("/Names")
    if isinstance(names, ArrayObject):
        if len(names) % 2:
            raise ValueError("embedded-file name tree has an odd number of entries")
        for index in range(0, len(names), 2):
            if len(entries) >= _PDF_ATTACHMENT_MAX_COUNT:
                raise ValueError(f"PDF has more than {_PDF_ATTACHMENT_MAX_COUNT} attachments")
            entries.append((_pdf_text(names[index]), names[index + 1]))
    kids = node.get("/Kids")
    if isinstance(kids, ArrayObject):
        for kid in kids:
            _collect_name_tree(reader, _resolve(reader, kid), entries, depth + 1)


def _attachment_entries(reader: Any) -> list[tuple[str, Any]]:
    """(name-tree key, file specification) pairs from EmbeddedFiles and /AF."""
    from pypdf.generic import ArrayObject, DictionaryObject

    root = reader.trailer["/Root"]
    entries: list[tuple[str, Any]] = []
    names = root.get("/Names")
    if names is not None:
        names = _resolve(reader, names)
        if isinstance(names, DictionaryObject):
            tree = names.get("/EmbeddedFiles")
            if tree is not None:
                _collect_name_tree(reader, _resolve(reader, tree), entries, 0)
    associated = root.get("/AF")
    if associated is not None:
        associated = _resolve(reader, associated)
        if isinstance(associated, ArrayObject):
            if len(entries) + len(associated) > _PDF_ATTACHMENT_MAX_COUNT:
                raise ValueError(f"PDF has more than {_PDF_ATTACHMENT_MAX_COUNT} attachments")
            entries.extend(("", item) for item in associated)
    # The same file is often listed in both EmbeddedFiles and /AF; keep one.
    unique: list[tuple[str, Any]] = []
    seen: set[tuple[int, int]] = set()
    for key, entry in entries:
        filespec = _resolve(reader, entry)
        stream = _embedded_stream(filespec) if isinstance(filespec, DictionaryObject) else None
        ref = getattr(stream, "indirect_reference", None)
        if ref is not None:
            marker = (ref.idnum, ref.generation)
            if marker in seen:
                continue
            seen.add(marker)
        unique.append((key, entry))
    return unique


def _file_specification(reader: Any, entry: Any) -> Any:
    from pypdf.generic import DictionaryObject

    filespec = _resolve(reader, entry)
    if not isinstance(filespec, DictionaryObject):
        raise ValueError("PDF attachment entry is not a file specification")
    return filespec


def _embedded_stream(filespec: Any) -> Any:
    from pypdf.generic import DictionaryObject

    embedded = filespec.get("/EF")
    embedded = embedded.get_object() if hasattr(embedded, "get_object") else embedded
    stream = embedded.get("/F") if isinstance(embedded, DictionaryObject) else None
    if stream is None:
        raise ValueError("PDF attachment has no embedded file stream")
    return stream.get_object() if hasattr(stream, "get_object") else stream


def _attachment_name(filespec: Any, key: str) -> str:
    for entry in ("/UF", "/F"):
        value = filespec.get(entry)
        if value is not None:
            return _pdf_text(value)
    return key


def _attachment_size(stream: Any) -> int:
    params = stream.get("/Params")
    if params is not None:
        size = params.get_object().get("/Size")
        if isinstance(size, int) and size >= 0:
            return int(size)
    return len(stream.get_data())


def _attachment_info(key: str, filespec: Any) -> PdfAttachmentInfo:
    stream = _embedded_stream(filespec)
    size = _attachment_size(stream)
    if size > _MAX_ATTACHMENT_BYTES:
        raise ValueError(f"PDF attachment exceeds the {_MAX_ATTACHMENT_BYTES} byte limit")
    subtype = stream.get("/Subtype")
    description = filespec.get("/Desc")
    relationship = filespec.get("/AFRelationship")
    return PdfAttachmentInfo(
        name=_attachment_name(filespec, key),
        mime_type=str(subtype).lstrip("/") if subtype is not None else "application/octet-stream",
        size=size,
        description=str(description) if description is not None else None,
        relationship=str(relationship).lstrip("/") if relationship is not None else None,
    )


def list_pdf_attachments(pdf_bytes: bytes, *, password: str | None = None) -> list[PdfAttachmentInfo]:
    """List the embedded files of ``pdf_bytes`` (name tree and catalog ``/AF``).

    Encrypted PDFs are decrypted in memory with ``password`` (user or owner);
    permission-only PDFs open without one. The password is never logged.
    """
    reader, _ = _open_pdf_reader(pdf_bytes, password)
    return [_attachment_info(key, _file_specification(reader, entry)) for key, entry in _attachment_entries(reader)]


def extract_pdf_attachment(pdf_bytes: bytes, name: str, *, password: str | None = None) -> bytes:
    """Return the embedded file ``name`` (matches the name-tree key, ``/UF`` or ``/F``).

    Raises ``ValueError`` when the attachment is missing or exceeds the 64 MiB
    extraction limit. The password is never included in errors or logs.
    """
    if not isinstance(name, str) or not name:
        raise ValueError("PDF attachment name must be a non-empty string")
    reader, _ = _open_pdf_reader(pdf_bytes, password)
    for key, entry in _attachment_entries(reader):
        filespec = _file_specification(reader, entry)
        candidates = {key}
        for field in ("/UF", "/F"):
            value = filespec.get(field)
            if value is not None:
                candidates.add(_pdf_text(value))
        if name not in candidates:
            continue
        data = bytes(_embedded_stream(filespec).get_data())
        if len(data) > _MAX_ATTACHMENT_BYTES:
            raise ValueError(f"PDF attachment exceeds the {_MAX_ATTACHMENT_BYTES} byte limit")
        return data
    raise ValueError(f"PDF attachment not found: {name!r}")

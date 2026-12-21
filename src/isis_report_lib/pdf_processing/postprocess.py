"""Metadata, compliance and protection post-processing in one pass."""

from __future__ import annotations

import hashlib
import io
import re
from typing import Any

from isis_report_lib.errors import PdfOptionError
from isis_report_lib.pdf_options import _normalize_factur_x
from isis_report_lib.pdf_processing.attachments import _normalize_attachments
from isis_report_lib.pdf_processing.common import (
    _MAX_ATTACHMENT_BYTES,
    _PDF_A4_VALUES,
    _PDF_A_PROFILES,
    _PDF_A_VALUES,
    _pypdf,
)
from isis_report_lib.pdf_processing.compliance import _add_cid_sets, _check_pdfa1_restrictions, _prepare_pdf_ua2
from isis_report_lib.pdf_processing.encryption import _normalize_encryption, _permission_flags
from isis_report_lib.pdf_processing.metadata import _add_output_intent, _normalize_metadata, _xmp

_REPRO_DATE = re.compile(rb"D(?::|\\072)\d{14,}(?:Z|(?:[+-]|\\053|\\055)\d{2}(?:'|\\047)\d{2}(?:'|\\047))?")
_REPRO_XMP_DATE = re.compile(
    rb"(<(?:xmp:)?(?:CreateDate|ModifyDate|MetadataDate)>)[^<]*(</(?:xmp:)?(?:CreateDate|ModifyDate|MetadataDate)>)"
)


def _normalize_pdf_dates(data: bytes) -> bytes:
    """Replace PDF and XMP timestamps with a fixed epoch (reproducible output)."""
    data = _REPRO_DATE.sub(b"D:20000101000000Z", data)
    return _REPRO_XMP_DATE.sub(rb"\g<1>2000-01-01T00:00:00Z\g<2>", data)


def apply_pdf_metadata(
    pdf_bytes: bytes,
    metadata: dict[str, Any] | None = None,
    pdf_ua: bool = False,
    pdf_a: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    encryption: dict[str, Any] | None = None,
    pdf_ua2: bool = False,
    reproducible: bool = False,
    factur_x: Any | None = None,
) -> bytes:
    """Return ``pdf_bytes`` with Info metadata, PDF/UA, PDF/A and/or encryption.

    ``metadata`` keys: ``title``, ``author``, ``subject``, ``keywords``,
    ``language`` and ``creator``. With ``pdf_ua=True`` the catalog gets
    ``/Lang``, ``/MarkInfo``, ``/ViewerPreferences`` and an XMP packet with the
    ``pdfuaid`` marker; ``pdf_ua2=True`` writes the PDF/UA-2 marker (PDF 2.0)
    and repairs the structure tree. ``pdf_a`` accepts ``"1a"``, ``"1b"``,
    ``"2a"``, ``"2b"``, ``"2u"``, ``"3a"``, ``"3b"``, ``"3u"``, ``"4"``,
    ``"4e"`` or ``"4f"`` and adds the ICC output intent plus ``pdfaid`` XMP
    (part 1 also adds CIDSet streams and writes PDF 1.4). Attachments are
    embedded files (``name``, ``data``, ``mime_type``, ``description`` and
    ``relationship`` - Data by default); PDF/A-1 and PDF/A-2 reject them,
    PDF/A-3 and PDF/A-4 accept them, PDF/A-4f requires one. ``encryption`` accepts
    ``user_password``, ``owner_password`` and a ``permissions`` mapping; it
    uses AES-256 and cannot be combined with PDF/A or PDF/UA. PDF/A-4 cannot
    be combined with PDF/UA-1, PDF/A-1 cannot be combined with PDF/UA-1, and
    PDF/UA-2 requires PDF 2.0 (PDF/A-4 or no PDF/A profile).

    ``reproducible=True`` normalizes the PDF and XMP timestamps and derives a
    stable trailer ``/ID`` from the normalized input, so the same input renders
    the same bytes. It cannot be combined with ``encryption`` (random keys).

    ``factur_x`` accepts a ``FacturX`` builder, a mapping or an XML string and
    embeds it as the Factur-X/ZUGFeRD invoice (``factur-x.xml`` with ``/Data``
    and the FX XMP extension schema). It selects PDF/A-3b when no ``pdf_a`` is
    given and rejects any other PDF/A profile or encryption.
    """
    if not isinstance(pdf_ua, bool):
        raise PdfOptionError("PDF/UA and reproducible flags must be booleans", field="pdf_ua")
    if not isinstance(pdf_ua2, bool):
        raise PdfOptionError("PDF/UA and reproducible flags must be booleans", field="pdf_ua2")
    if not isinstance(reproducible, bool):
        raise PdfOptionError("PDF/UA and reproducible flags must be booleans", field="reproducible")
    if pdf_ua and pdf_ua2:
        raise PdfOptionError("PDF/UA-1 and PDF/UA-2 cannot be combined", field="pdf_ua2")
    if pdf_a is not None and pdf_a not in _PDF_A_VALUES:
        raise PdfOptionError(
            "Unsupported PDF/A conformance (expected " + ", ".join(f"'{value}'" for value in sorted(_PDF_A_VALUES)) + ")",
            field="pdf_a",
        )
    factur_spec = _normalize_factur_x(factur_x)
    if factur_spec is not None:
        if pdf_a not in (None, "3b"):
            raise PdfOptionError("Factur-X requires PDF/A-3b; omit pdf_a or use pdf_a='3b'", field="pdf_a")
        pdf_a = "3b"
    part = _PDF_A_PROFILES[pdf_a][0] if pdf_a else None
    if pdf_a in _PDF_A4_VALUES and pdf_ua:
        raise PdfOptionError(f"PDF/A-{pdf_a.upper()} cannot be combined with PDF/UA-1; use PDF/UA-2", field="pdf_a")
    if part == "1" and pdf_ua:
        raise PdfOptionError("PDF/A-1 (PDF 1.4) cannot be combined with PDF/UA-1", field="pdf_a")
    if part is not None and part != "4" and pdf_ua2:
        raise PdfOptionError("PDF/UA-2 requires PDF 2.0; combine it with PDF/A-4 or no PDF/A profile", field="pdf_ua2")
    values = _normalize_metadata(metadata)
    attachment_specs = _normalize_attachments(attachments)
    encryption_spec = _normalize_encryption(encryption)
    if factur_spec is not None:
        if encryption_spec:
            raise PdfOptionError("Factur-X requires PDF/A-3b, which does not allow encryption", field="encryption")
        if any(spec["name"] == factur_spec["file_name"] for spec in attachment_specs):
            raise PdfOptionError(
                f"Factur-X is already attached as {factur_spec['file_name']!r}",
                field="attachments",
            )
        factur_data = factur_spec["xml"].encode("utf-8")
        if sum(len(spec["data"]) for spec in attachment_specs) + len(factur_data) > _MAX_ATTACHMENT_BYTES:
            raise PdfOptionError(f"PDF attachments exceed {_MAX_ATTACHMENT_BYTES} bytes", field="attachments")
        attachment_specs.append(
            {
                "name": factur_spec["file_name"],
                "data": factur_data,
                "mime_type": "application/xml",
                "description": "Factur-X invoice",
                "relationship": "Data",
            }
        )
    if part in ("1", "2") and attachment_specs:
        raise PdfOptionError(f"PDF/A-{pdf_a} does not allow embedded files; use PDF/A-3", field="attachments")
    if pdf_a == "4" and attachment_specs:
        raise PdfOptionError(
            "PDF/A-4 only allows PDF/A-compliant embedded files; use PDF/A-4e or PDF/A-4f",
            field="attachments",
        )
    if pdf_a == "4f" and not attachment_specs:
        raise PdfOptionError("PDF/A-4f requires at least one embedded file", field="attachments")
    if encryption_spec and (pdf_a or pdf_ua or pdf_ua2):
        raise PdfOptionError("PDF encryption cannot be combined with PDF/A or PDF/UA", field="encryption")
    if encryption_spec and reproducible:
        raise PdfOptionError("PDF encryption is not reproducible (random keys); drop reproducible=True", field="reproducible")
    if not values and not pdf_ua and not pdf_ua2 and not pdf_a and not attachment_specs and not encryption_spec and not reproducible:
        return pdf_bytes
    pypdf = _pypdf()
    from pypdf.generic import BooleanObject, DictionaryObject, NameObject, TextStringObject

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    writer = pypdf.PdfWriter(clone_from=reader)
    info: dict[str, str] = {}
    for key, name in (
        ("title", "/Title"),
        ("author", "/Author"),
        ("subject", "/Subject"),
        ("keywords", "/Keywords"),
        ("creator", "/Creator"),
    ):
        if key in values:
            info[name] = values[key]
    if info and part not in ("1", "4"):
        writer.add_metadata(info)
    if part in ("1", "4"):
        # PDF/A-4 forbids the Info dictionary without a catalog PieceInfo;
        # PDF/A-1 XMP must mirror every Info entry, so drop it instead.
        writer.metadata = None

    root = writer.root_object
    language = values.get("language")
    if language:
        root[NameObject("/Lang")] = TextStringObject(language)
    if pdf_ua or pdf_ua2:
        writer.pdf_header = "%PDF-2.0" if pdf_ua2 else "%PDF-1.7"
        if "/Lang" not in root and "language" not in values:
            root[NameObject("/Lang")] = TextStringObject("en-US")
        root[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
        viewer = root.get("/ViewerPreferences")
        viewer = viewer.get_object() if viewer is not None else DictionaryObject()
        viewer[NameObject("/DisplayDocTitle")] = BooleanObject(True)
        root[NameObject("/ViewerPreferences")] = viewer
    if pdf_a:
        writer.pdf_header = {"1": "%PDF-1.4", "4": "%PDF-2.0"}.get(part or "", "%PDF-1.7")
        if "/Lang" not in root and "language" not in values:
            root[NameObject("/Lang")] = TextStringObject("en-US")
        _add_output_intent(writer)
        if part == "1":
            _check_pdfa1_restrictions(writer)
    if pdf_ua or pdf_ua2 or pdf_a:
        ua_metadata = dict(values)
        ua_metadata.setdefault("title", str(reader.metadata.title) if reader.metadata and reader.metadata.title else "Report")
        writer.xmp_metadata = _xmp(ua_metadata, pdf_ua, pdf_a, pdf_ua2, factur_spec)
        metadata_stream = root["/Metadata"].get_object()
        metadata_stream[NameObject("/Type")] = NameObject("/Metadata")
        metadata_stream[NameObject("/Subtype")] = NameObject("/XML")
    if pdf_ua2:
        _prepare_pdf_ua2(writer)
    if part == "1":
        _add_cid_sets(writer)
    if pdf_a:
        if reproducible:
            from pypdf.generic import ArrayObject, ByteStringObject

            digest = hashlib.sha256(_normalize_pdf_dates(pdf_bytes)).digest()[:16]
            writer._file_identifiers = ArrayObject((ByteStringObject(digest), ByteStringObject(digest)))
        else:
            writer.generate_file_identifiers()
    for spec in attachment_specs:
        embedded = writer.add_attachment(spec["name"], spec["data"])
        embedded.subtype = NameObject("/" + spec["mime_type"])
        embedded.pdf_object[NameObject("/UF")] = TextStringObject(spec["name"])
        embedded.associated_file_relationship = NameObject("/" + spec["relationship"])
        embedded.description = TextStringObject(spec["description"] or "Source data")
        associated = root.get("/AF")
        if associated is None:
            from pypdf.generic import ArrayObject

            associated = ArrayObject()
            root[NameObject("/AF")] = associated
        associated.append(embedded.pdf_object.indirect_reference)

    if encryption_spec:
        writer.pdf_header = "%PDF-1.7"
        writer.encrypt(
            encryption_spec["user_password"],
            encryption_spec["owner_password"],
            permissions_flag=_permission_flags(encryption_spec["permissions"]),
            algorithm="AES-256",
        )

    out = io.BytesIO()
    writer.write(out)
    data = out.getvalue()
    return _normalize_pdf_dates(data) if reproducible else data

"""Optional PDF metadata, compliance markers, encryption and font audit (pypdf).

The Chromium backend writes the visual PDF; this module post-processes it with
Info/XMP metadata, PDF/UA catalog markers, PDF/A output intents, attachments and
AES-256 encryption, and reads encrypted PDFs for auditing. It does not certify
conformance: run veraPDF (or another validator) before claiming PDF/UA or PDF/A.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any
from xml.sax.saxutils import escape

_METADATA_KEYS = {"title", "author", "subject", "keywords", "language", "creator"}
_PDF_A_VALUES = {"2b", "3b", "4", "4e", "4f"}
_PDF_A4_VALUES = {"4", "4e", "4f"}
_MAX_ATTACHMENT_BYTES = 64 * 1024 * 1024
_MAX_PASSWORD_BYTES = 127
_PERMISSION_NAMES = {
    "print": "PRINT",
    "modify": "MODIFY",
    "copy": "EXTRACT",
    "annotate": "ADD_OR_MODIFY",
    "fill_forms": "FILL_FORM_FIELDS",
    "extract_text": "EXTRACT_TEXT_AND_GRAPHICS",
    "assemble": "ASSEMBLE_DOC",
    "print_high_quality": "PRINT_TO_REPRESENTATION",
}


def _pypdf():
    try:
        import pypdf
    except ImportError as exc:  # pragma: no cover - exercised when the extra is absent
        raise ImportError("PDF metadata/font audit requires the 'pdf' extra: pip install isis-report-lib[pdf]") from exc
    return pypdf


@lru_cache(maxsize=1)
def _srgb_profile() -> bytes:
    """Return the unmodified ICC sRGB profile bundled for PDF/A output intents."""
    return files("isis_report_lib").joinpath("assets/sRGB2014.icc").read_bytes()


def _normalize_metadata(metadata: dict[str, Any] | None) -> dict[str, str]:
    if metadata is None:
        return {}
    if not isinstance(metadata, dict):
        raise ValueError("PDF metadata must be an object")
    unknown = set(metadata) - _METADATA_KEYS
    if unknown:
        raise ValueError(f"Unsupported PDF metadata keys: {', '.join(sorted(unknown))}")
    values: dict[str, str] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if not isinstance(value, str):
            raise ValueError(f"PDF metadata {key!r} must be a string")
        values[key] = value
    return values


def _xmp(metadata: dict[str, str], pdf_ua: bool, pdf_a: str | None) -> bytes:
    title = escape(metadata.get("title", "Report"))
    author = escape(metadata.get("author", ""))
    subject = escape(metadata.get("subject", ""))
    keywords = escape(metadata.get("keywords", ""))
    language = escape(metadata.get("language", "en-US"))
    ua = "   <pdfuaid:part>1</pdfuaid:part>\n" if pdf_ua else ""
    pdfa = ""
    if pdf_a:
        part, conformance = {
            "2b": ("2", "B"),
            "3b": ("3", "B"),
            "4": ("4", None),
            "4e": ("4", "E"),
            "4f": ("4", "F"),
        }[pdf_a]
        pdfa = f"   <pdfaid:part>{part}</pdfaid:part>\n"
        if conformance:
            pdfa += f"   <pdfaid:conformance>{conformance}</pdfaid:conformance>\n"
        if part == "4":
            pdfa += "   <pdfaid:rev>2020</pdfaid:rev>\n"
    packet = f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:pdfuaid="http://www.aiim.org/pdfua/ns/id/" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">
   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>
   <dc:creator><rdf:Seq><rdf:li>{author}</rdf:li></rdf:Seq></dc:creator>
   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{subject}</rdf:li></rdf:Alt></dc:description>
   <pdf:Keywords>{keywords}</pdf:Keywords>
   <dc:language><rdf:Bag><rdf:li>{language}</rdf:li></rdf:Bag></dc:language>
{ua}{pdfa}  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    return packet.encode("utf-8")


def _normalize_attachments(attachments: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if attachments is None:
        return []
    if not isinstance(attachments, list):
        raise ValueError("PDF attachments must be a list")
    allowed = {"name", "data", "mime_type", "description"}
    names: set[str] = set()
    total = 0
    specs: list[dict[str, Any]] = []
    for item in attachments:
        if not isinstance(item, dict):
            raise ValueError("Each PDF attachment must be an object")
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"Unsupported PDF attachment keys: {', '.join(sorted(unknown))}")
        name = item.get("name")
        data = item.get("data")
        if not isinstance(name, str) or not name.strip() or "\x00" in name:
            raise ValueError("PDF attachment name must be a non-empty string without NUL")
        if name in names:
            raise ValueError(f"Duplicate PDF attachment name: {name!r}")
        if not isinstance(data, (bytes, bytearray)):
            raise ValueError(f"PDF attachment {name!r} data must be bytes")
        mime_type = item.get("mime_type", "application/octet-stream")
        if not isinstance(mime_type, str) or not mime_type.strip():
            raise ValueError(f"PDF attachment {name!r} mime_type must be a non-empty string")
        description = item.get("description", "")
        if not isinstance(description, str):
            raise ValueError(f"PDF attachment {name!r} description must be a string")
        total += len(data)
        if total > _MAX_ATTACHMENT_BYTES:
            raise ValueError(f"PDF attachments exceed {_MAX_ATTACHMENT_BYTES} bytes")
        names.add(name)
        specs.append({"name": name, "data": bytes(data), "mime_type": mime_type, "description": description})
    return specs


def _normalize_encryption(encryption: dict[str, Any] | None) -> dict[str, Any] | None:
    if encryption is None:
        return None
    if not isinstance(encryption, dict):
        raise ValueError("PDF encryption must be an object")
    unknown = set(encryption) - {"user_password", "owner_password", "permissions"}
    if unknown:
        raise ValueError(f"Unsupported PDF encryption keys: {', '.join(sorted(unknown))}")
    user = encryption.get("user_password", "")
    owner = encryption.get("owner_password")
    if not isinstance(user, str) or (owner is not None and not isinstance(owner, str)):
        raise ValueError("PDF encryption passwords must be strings")
    if "\x00" in user or (isinstance(owner, str) and "\x00" in owner):
        raise ValueError("PDF encryption passwords must not contain NUL")
    for password in (user, owner):
        if isinstance(password, str) and len(password.encode("utf-8")) > _MAX_PASSWORD_BYTES:
            raise ValueError(f"PDF encryption passwords are limited to {_MAX_PASSWORD_BYTES} UTF-8 bytes")
    if owner is None:
        owner = user
    if not user and not owner:
        raise ValueError("PDF encryption requires a user or owner password")
    if not owner and user:
        raise ValueError("PDF encryption owner_password must not be empty when user_password is set")
    permissions = encryption.get("permissions", {})
    if not isinstance(permissions, dict):
        raise ValueError("PDF encryption permissions must be an object")
    unknown_permissions = set(permissions) - set(_PERMISSION_NAMES)
    if unknown_permissions:
        raise ValueError(f"Unsupported PDF permission names: {', '.join(sorted(unknown_permissions))}")
    for value in permissions.values():
        if not isinstance(value, bool):
            raise ValueError("PDF permissions must be booleans")
    return {"user_password": user, "owner_password": owner, "permissions": permissions}


def _permission_flags(permissions: dict[str, bool]) -> Any:
    from pypdf.constants import UserAccessPermissions

    flags = UserAccessPermissions(0xFFFFFFFC)
    for name, allowed in permissions.items():
        flag = getattr(UserAccessPermissions, _PERMISSION_NAMES[name])
        if not allowed:
            flags &= ~flag
    if not permissions.get("print", True):
        flags &= ~UserAccessPermissions.PRINT_TO_REPRESENTATION
    return flags


def _add_output_intent(writer: Any) -> None:
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, TextStringObject

    profile = DecodedStreamObject()
    profile.set_data(_srgb_profile())
    profile.update({NameObject("/N"): NumberObject(3), NameObject("/Alternate"): NameObject("/DeviceRGB")})
    profile_ref = writer._add_object(profile)
    intent = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/OutputIntent"),
            NameObject("/S"): NameObject("/GTS_PDFA1"),
            NameObject("/OutputConditionIdentifier"): TextStringObject("sRGB IEC61966-2.1"),
            NameObject("/Info"): TextStringObject("sRGB IEC61966-2.1"),
            NameObject("/DestOutputProfile"): profile_ref,
        }
    )
    writer.root_object[NameObject("/OutputIntents")] = ArrayObject([writer._add_object(intent)])


def apply_pdf_metadata(
    pdf_bytes: bytes,
    metadata: dict[str, Any] | None = None,
    pdf_ua: bool = False,
    pdf_a: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    encryption: dict[str, Any] | None = None,
) -> bytes:
    """Return ``pdf_bytes`` with Info metadata, PDF/UA, PDF/A and/or encryption.

    ``metadata`` keys: ``title``, ``author``, ``subject``, ``keywords``,
    ``language`` and ``creator``. With ``pdf_ua=True`` the catalog gets
    ``/Lang``, ``/MarkInfo``, ``/ViewerPreferences`` and an XMP packet with the
    ``pdfuaid`` marker. ``pdf_a`` accepts ``"2b"``, ``"3b"``, ``"4"``, ``"4e"``
    or ``"4f"`` and adds the ICC output intent plus ``pdfaid`` XMP. Attachments
    are embedded files; PDF/A-2b rejects them, PDF/A-3b and PDF/A-4 accept
    them, PDF/A-4f requires one. ``encryption`` accepts ``user_password``,
    ``owner_password`` and a ``permissions`` mapping; it uses AES-256 and
    cannot be combined with PDF/A or PDF/UA. PDF/A-4 cannot be combined with
    PDF/UA-1.
    """
    if not isinstance(pdf_ua, bool):
        raise ValueError("PDF/UA flag must be a boolean")
    if pdf_a is not None and pdf_a not in _PDF_A_VALUES:
        raise ValueError("Unsupported PDF/A conformance (expected '2b', '3b', '4', '4e' or '4f')")
    if pdf_a in _PDF_A4_VALUES and pdf_ua:
        raise ValueError(f"PDF/A-{pdf_a.upper()} cannot be combined with PDF/UA-1 (PDF/UA-2 is not supported)")
    values = _normalize_metadata(metadata)
    attachment_specs = _normalize_attachments(attachments)
    encryption_spec = _normalize_encryption(encryption)
    if pdf_a == "2b" and attachment_specs:
        raise ValueError("PDF/A-2b does not allow embedded files; use PDF/A-3b")
    if pdf_a == "4" and attachment_specs:
        raise ValueError("PDF/A-4 only allows PDF/A-compliant embedded files; use PDF/A-4e or PDF/A-4f")
    if pdf_a == "4f" and not attachment_specs:
        raise ValueError("PDF/A-4f requires at least one embedded file")
    if encryption_spec and (pdf_a or pdf_ua):
        raise ValueError("PDF encryption cannot be combined with PDF/A or PDF/UA")
    if not values and not pdf_ua and not pdf_a and not attachment_specs and not encryption_spec:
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
    if info and pdf_a not in _PDF_A4_VALUES:
        writer.add_metadata(info)
    if pdf_a in _PDF_A4_VALUES:
        # PDF/A-4 forbids the Info dictionary without a catalog PieceInfo.
        writer.metadata = None

    root = writer.root_object
    language = values.get("language")
    if language:
        root[NameObject("/Lang")] = TextStringObject(language)
    if pdf_ua:
        writer.pdf_header = "%PDF-1.7"
        if "/Lang" not in root and "language" not in values:
            root[NameObject("/Lang")] = TextStringObject("en-US")
        root[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
        viewer = root.get("/ViewerPreferences")
        viewer = viewer.get_object() if viewer is not None else DictionaryObject()
        viewer[NameObject("/DisplayDocTitle")] = BooleanObject(True)
        root[NameObject("/ViewerPreferences")] = viewer
    if pdf_a:
        writer.pdf_header = "%PDF-2.0" if pdf_a in _PDF_A4_VALUES else "%PDF-1.7"
        if "/Lang" not in root and "language" not in values:
            root[NameObject("/Lang")] = TextStringObject("en-US")
        _add_output_intent(writer)
    if pdf_ua or pdf_a:
        ua_metadata = dict(values)
        ua_metadata.setdefault("title", str(reader.metadata.title) if reader.metadata and reader.metadata.title else "Report")
        writer.xmp_metadata = _xmp(ua_metadata, pdf_ua, pdf_a)
        metadata_stream = root["/Metadata"].get_object()
        metadata_stream[NameObject("/Type")] = NameObject("/Metadata")
        metadata_stream[NameObject("/Subtype")] = NameObject("/XML")
    if pdf_a:
        writer.generate_file_identifiers()
    for spec in attachment_specs:
        embedded = writer.add_attachment(spec["name"], spec["data"])
        embedded.subtype = NameObject("/" + spec["mime_type"])
        embedded.pdf_object[NameObject("/UF")] = TextStringObject(spec["name"])
        embedded.associated_file_relationship = NameObject("/Data")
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
    return out.getvalue()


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


def decrypt_pdf(pdf_bytes: bytes, password: str = "") -> bytes:
    """Return an unencrypted copy of ``pdf_bytes``.

    ``password`` may be the user or owner password; the empty default works for
    PDFs that only restrict permissions. Unencrypted input is returned
    unchanged. The returned bytes are no longer protected, and the password is
    never included in errors or logs.
    """
    reader, was_encrypted = _open_pdf_reader(pdf_bytes, password)
    if not was_encrypted:
        return pdf_bytes
    pypdf = _pypdf()
    writer = pypdf.PdfWriter(clone_from=reader)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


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

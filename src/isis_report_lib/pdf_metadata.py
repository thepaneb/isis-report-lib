"""Optional PDF metadata, PDF/UA markers and font audit (pypdf).

The Chromium backend writes the visual PDF; this module post-processes it with
Info/XMP metadata and the PDF/UA catalog markers. It does not certify
conformance: run veraPDF (or another validator) before claiming PDF/UA.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any
from xml.sax.saxutils import escape

_METADATA_KEYS = {"title", "author", "subject", "keywords", "language", "creator"}
_PDF_A_VALUES = {"2b", "3b"}
_MAX_ATTACHMENT_BYTES = 64 * 1024 * 1024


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
        part = "2" if pdf_a == "2b" else "3"
        pdfa = f"   <pdfaid:part>{part}</pdfaid:part>\n   <pdfaid:conformance>B</pdfaid:conformance>\n"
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
) -> bytes:
    """Return ``pdf_bytes`` with Info metadata, PDF/UA and/or PDF/A markers.

    ``metadata`` keys: ``title``, ``author``, ``subject``, ``keywords``,
    ``language`` and ``creator``. With ``pdf_ua=True`` the catalog gets
    ``/Lang``, ``/MarkInfo``, ``/ViewerPreferences`` and an XMP packet with the
    ``pdfuaid`` marker. ``pdf_a`` accepts ``"2b"`` or ``"3b"`` and adds the ICC
    output intent plus ``pdfaid`` XMP. Attachments are embedded files; PDF/A-2b
    rejects them, PDF/A-3b accepts them.
    """
    if not isinstance(pdf_ua, bool):
        raise ValueError("PDF/UA flag must be a boolean")
    if pdf_a not in (None, "2b", "3b"):
        raise ValueError("Unsupported PDF/A conformance (expected '2b' or '3b')")
    values = _normalize_metadata(metadata)
    attachment_specs = _normalize_attachments(attachments)
    if pdf_a == "2b" and attachment_specs:
        raise ValueError("PDF/A-2b does not allow embedded files; use PDF/A-3b")
    if not values and not pdf_ua and not pdf_a and not attachment_specs:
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
    if info:
        writer.add_metadata(info)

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
        writer.pdf_header = "%PDF-1.7"
        if "/Lang" not in root and "language" not in values:
            root[NameObject("/Lang")] = TextStringObject("en-US")
        _add_output_intent(writer)
    if pdf_ua or pdf_a:
        ua_metadata = dict(values)
        ua_metadata.setdefault("title", str(reader.metadata.title) if reader.metadata and reader.metadata.title else "Report")
        writer.xmp_metadata = _xmp(ua_metadata, pdf_ua, pdf_a)
    for spec in attachment_specs:
        embedded = writer.add_attachment(spec["name"], spec["data"])
        embedded.subtype = NameObject("/" + spec["mime_type"])
        if spec["description"]:
            embedded.description = TextStringObject(spec["description"])
        associated = root.get("/AF")
        if associated is None:
            from pypdf.generic import ArrayObject

            associated = ArrayObject()
            root[NameObject("/AF")] = associated
        associated.append(writer._add_object(embedded.pdf_object))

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


def audit_pdf_fonts(pdf_bytes: bytes) -> list[FontAudit]:
    """List the fonts used by ``pdf_bytes`` and whether each one is embedded."""
    pypdf = _pypdf()
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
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

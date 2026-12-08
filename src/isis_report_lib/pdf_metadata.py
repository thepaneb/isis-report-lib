"""Optional PDF metadata, PDF/UA markers and font audit (pypdf).

The Chromium backend writes the visual PDF; this module post-processes it with
Info/XMP metadata and the PDF/UA catalog markers. It does not certify
conformance: run veraPDF (or another validator) before claiming PDF/UA.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any
from xml.sax.saxutils import escape

_METADATA_KEYS = {"title", "author", "subject", "keywords", "language", "creator"}


def _pypdf():
    try:
        import pypdf
    except ImportError as exc:  # pragma: no cover - exercised when the extra is absent
        raise ImportError("PDF metadata/font audit requires the 'pdf' extra: pip install isis-report-lib[pdf]") from exc
    return pypdf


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


def _xmp(metadata: dict[str, str], pdf_ua: bool) -> bytes:
    title = escape(metadata.get("title", "Report"))
    author = escape(metadata.get("author", ""))
    subject = escape(metadata.get("subject", ""))
    keywords = escape(metadata.get("keywords", ""))
    language = escape(metadata.get("language", "en-US"))
    ua = "   <pdfuaid:part>1</pdfuaid:part>\n" if pdf_ua else ""
    packet = f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:pdfuaid="http://www.aiim.org/pdfua/ns/id/">
   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>
   <dc:creator><rdf:Seq><rdf:li>{author}</rdf:li></rdf:Seq></dc:creator>
   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{subject}</rdf:li></rdf:Alt></dc:description>
   <pdf:Keywords>{keywords}</pdf:Keywords>
   <dc:language><rdf:Bag><rdf:li>{language}</rdf:li></rdf:Bag></dc:language>
{ua}  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    return packet.encode("utf-8")


def apply_pdf_metadata(
    pdf_bytes: bytes,
    metadata: dict[str, Any] | None = None,
    pdf_ua: bool = False,
) -> bytes:
    """Return ``pdf_bytes`` with Info metadata and optional PDF/UA markers.

    ``metadata`` keys: ``title``, ``author``, ``subject``, ``keywords``,
    ``language`` and ``creator``. With ``pdf_ua=True`` the catalog gets
    ``/Lang``, ``/MarkInfo``, ``/ViewerPreferences`` and an XMP packet with the
    ``pdfuaid`` marker; the PDF header becomes 1.7.
    """
    if not isinstance(pdf_ua, bool):
        raise ValueError("PDF/UA flag must be a boolean")
    values = _normalize_metadata(metadata)
    if not values and not pdf_ua:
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
        ua_metadata = dict(values)
        ua_metadata.setdefault("title", str(reader.metadata.title) if reader.metadata and reader.metadata.title else "Report")
        writer.xmp_metadata = _xmp(ua_metadata, True)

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

"""Info/XMP metadata and the PDF/A output intent."""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
from typing import Any
from xml.sax.saxutils import escape

from isis_report_lib.errors import PdfOptionError
from isis_report_lib.pdf_processing.common import _PDF_A_PROFILES, _add_object

_METADATA_KEYS = {"title", "author", "subject", "keywords", "language", "creator"}


@lru_cache(maxsize=1)
def _srgb_profile() -> bytes:
    """Return the unmodified ICC sRGB profile bundled for PDF/A output intents."""
    return files("isis_report_lib").joinpath("assets/sRGB2014.icc").read_bytes()


def _normalize_metadata(metadata: dict[str, Any] | None) -> dict[str, str]:
    if metadata is None:
        return {}
    if not isinstance(metadata, dict):
        raise PdfOptionError("PDF metadata must be an object", field="metadata")
    unknown = set(metadata) - _METADATA_KEYS
    if unknown:
        raise PdfOptionError(
            f"Unsupported PDF metadata keys: {', '.join(sorted(unknown))}",
            field=f"metadata.{sorted(unknown)[0]}",
        )
    values: dict[str, str] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if not isinstance(value, str):
            raise PdfOptionError(f"PDF metadata {key!r} must be a string", field=f"metadata.{key}")
        values[key] = value
    return values


def _xmp(metadata: dict[str, str], pdf_ua: bool, pdf_a: str | None, pdf_ua2: bool = False) -> bytes:
    title = escape(metadata.get("title", "Report"))
    author = escape(metadata.get("author", ""))
    subject = escape(metadata.get("subject", ""))
    keywords = escape(metadata.get("keywords", ""))
    language = escape(metadata.get("language", "en-US"))
    if pdf_ua2:
        ua = "   <pdfuaid:part>2</pdfuaid:part>\n   <pdfuaid:rev>2024</pdfuaid:rev>\n"
    elif pdf_ua:
        ua = "   <pdfuaid:part>1</pdfuaid:part>\n"
    else:
        ua = ""
    pdfa = ""
    if pdf_a:
        part, conformance = _PDF_A_PROFILES[pdf_a]
        pdfa = f"   <pdfaid:part>{part}</pdfaid:part>\n"
        if conformance:
            pdfa += f"   <pdfaid:conformance>{conformance}</pdfaid:conformance>\n"
        if part == "4":
            pdfa += "   <pdfaid:rev>2020</pdfaid:rev>\n"
    ua_extension = ""
    if (pdf_ua or pdf_ua2) and pdf_a:
        ua_extension = (
            '\n   <pdfaExtension:schemas><rdf:Bag><rdf:li rdf:parseType="Resource">'
            "<pdfaSchema:schema>PDF/UA Universal Accessibility Schema</pdfaSchema:schema>"
            "<pdfaSchema:namespaceURI>http://www.aiim.org/pdfua/ns/id/</pdfaSchema:namespaceURI>"
            "<pdfaSchema:prefix>pdfuaid</pdfaSchema:prefix>"
            '<pdfaSchema:property><rdf:Seq><rdf:li rdf:parseType="Resource">'
            "<pdfaProperty:name>part</pdfaProperty:name>"
            "<pdfaProperty:valueType>Integer</pdfaProperty:valueType>"
            "<pdfaProperty:category>internal</pdfaProperty:category>"
            "<pdfaProperty:description>Part of ISO 14289 standard</pdfaProperty:description>"
            "</rdf:li></rdf:Seq></pdfaSchema:property>"
            "</rdf:li></rdf:Bag></pdfaExtension:schemas>"
        )
    packet = f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:pdfuaid="http://www.aiim.org/pdfua/ns/id/" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/" xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#">
   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>
   <dc:creator><rdf:Seq><rdf:li>{author}</rdf:li></rdf:Seq></dc:creator>
   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{subject}</rdf:li></rdf:Alt></dc:description>
   <pdf:Keywords>{keywords}</pdf:Keywords>
   <dc:language><rdf:Bag><rdf:li>{language}</rdf:li></rdf:Bag></dc:language>
{ua}{pdfa}{ua_extension}  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    return packet.encode("utf-8")


def _add_output_intent(writer: Any) -> None:
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, TextStringObject

    profile = DecodedStreamObject()
    profile.set_data(_srgb_profile())
    profile.update({NameObject("/N"): NumberObject(3), NameObject("/Alternate"): NameObject("/DeviceRGB")})
    profile_ref = _add_object(writer, profile)
    intent = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/OutputIntent"),
            NameObject("/S"): NameObject("/GTS_PDFA1"),
            NameObject("/OutputConditionIdentifier"): TextStringObject("sRGB IEC61966-2.1"),
            NameObject("/Info"): TextStringObject("sRGB IEC61966-2.1"),
            NameObject("/DestOutputProfile"): profile_ref,
        }
    )
    writer.root_object[NameObject("/OutputIntents")] = ArrayObject([_add_object(writer, intent)])

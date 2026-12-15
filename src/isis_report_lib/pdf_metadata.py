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
_MAX_ATTACHMENT_BYTES = 64 * 1024 * 1024
_PDF_ATTACHMENT_MAX_COUNT = 1024
_MAX_NAME_TREE_DEPTH = 32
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


def _cid_set_bytes(cids: set[int]) -> bytes:
    """Bit set for PDF/A-1 CIDSet (MSB first), one bit per CID."""
    if not cids:
        return b"\x00"
    data = bytearray(max(cids) // 8 + 1)
    for cid in cids:
        data[cid // 8] |= 1 << (7 - cid % 8)
    return bytes(data)


def _width_cids(widths: Any) -> set[int]:
    """CIDs covered by a Type0 font /W array (they may render without text ops)."""
    from pypdf.generic import ArrayObject

    cids: set[int] = set()
    if not isinstance(widths, ArrayObject):
        return cids
    index = 0
    while index < len(widths):
        first = widths[index]
        if not isinstance(first, int) or isinstance(first, bool):
            break
        index += 1
        if index >= len(widths):
            break
        entry = widths[index]
        if isinstance(entry, ArrayObject):
            for offset in range(len(entry)):
                cid = first + offset
                if 0 <= cid <= 0xFFFF:
                    cids.add(cid)
            index += 1
        else:
            if not isinstance(entry, int) or isinstance(entry, bool):
                break
            for cid in range(max(first, 0), min(entry, 0xFFFF) + 1):
                cids.add(cid)
            index += 2
    return cids


def _add_cid_sets(writer: Any) -> None:
    """Attach a CIDSet stream to every Type0 font descriptor (PDF/A-1b)."""
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, IndirectObject, NameObject

    used: dict[int, set[int]] = {}
    for page in writer.pages:
        _scan_stream_cids(writer, page.get_contents(), page.get("/Resources"), used, 0)

    pending: dict[int, set[int]] = {}
    descriptors: dict[int, Any] = {}
    for index, obj in enumerate(writer._objects, start=1):
        if not isinstance(obj, DictionaryObject):
            continue
        if obj.get("/Type") != "/Font" or obj.get("/Subtype") != "/Type0":
            continue
        descendants = obj.get("/DescendantFonts")
        descendants = _resolve(writer, descendants) if descendants is not None else None
        if not isinstance(descendants, ArrayObject) or not descendants:
            continue
        descendant = _resolve(writer, descendants[0])
        if not isinstance(descendant, DictionaryObject):
            continue
        descriptor = descendant.get("/FontDescriptor")
        if not isinstance(descriptor, IndirectObject):
            continue
        cids = pending.setdefault(descriptor.idnum, set())
        cids.update(used.get(index, set()))
        cids.update(_width_cids(descendant.get("/W")))
        descriptors[descriptor.idnum] = descriptor
    for descriptor_id, cids in pending.items():
        stream = DecodedStreamObject()
        stream.set_data(_cid_set_bytes(cids))
        descriptor = _resolve(writer, descriptors[descriptor_id])
        descriptor[NameObject("/CIDSet")] = writer._add_object(stream)


def _scan_stream_cids(writer: Any, contents: Any, resources: Any, used: dict[int, set[int]], depth: int) -> None:
    """Collect 2-byte CIDs shown by text operators (pages and form XObjects)."""
    from pypdf.generic import ArrayObject, ContentStream, DictionaryObject, IndirectObject

    if contents is None or depth > 8:
        return
    font_map: dict[str, Any] = {}
    xobject_map: dict[str, Any] = {}
    resources = _resolve(writer, resources) if resources is not None else None
    if isinstance(resources, DictionaryObject):
        fonts = resources.get("/Font")
        fonts = _resolve(writer, fonts) if fonts is not None else None
        if isinstance(fonts, DictionaryObject):
            font_map = {str(name): ref for name, ref in fonts.items() if isinstance(ref, IndirectObject)}
        xobjects = resources.get("/XObject")
        xobjects = _resolve(writer, xobjects) if xobjects is not None else None
        if isinstance(xobjects, DictionaryObject):
            xobject_map = {str(name): ref for name, ref in xobjects.items()}
    try:
        stream = ContentStream(contents, writer)
    except Exception:  # malformed content stream: widths still cover the CIDs
        return
    current = None
    for operands, operator in stream.operations:
        if operator == b"Tf" and operands:
            current = font_map.get(str(operands[0]))
        elif operator in (b"Tj", b"TJ") and current is not None and operands:
            bucket = used.setdefault(current.idnum, set())
            target = operands[0]
            items = target if isinstance(target, ArrayObject) else [target]
            for item in items:
                if isinstance(item, str):
                    original = getattr(item, "original_bytes", None)
                    data = bytes(original) if original is not None else item.encode("utf-8", errors="surrogatepass")
                elif isinstance(item, (bytes, bytearray)):
                    data = bytes(item)
                else:
                    continue
                for index in range(0, len(data) - 1, 2):
                    bucket.add((data[index] << 8) | data[index + 1])
        elif operator == b"Do" and operands:
            xobject = _resolve(writer, xobject_map.get(str(operands[0]))) if xobject_map.get(str(operands[0])) is not None else None
            if isinstance(xobject, DictionaryObject) and xobject.get("/Subtype") == "/Form":
                _scan_stream_cids(writer, xobject, xobject.get("/Resources") or resources, used, depth + 1)


_UA2_NAMESPACE = "http://iso.org/pdf2/ssn"
_MAX_STRUCTURE_DEPTH = 256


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


def _struct_items(writer: Any, ref: Any) -> list:
    """Return the /K children of a structure element (always a list)."""
    from pypdf.generic import ArrayObject

    kids = _resolve(writer, ref).get("/K")
    if kids is None:
        return []
    if isinstance(kids, ArrayObject):
        return list(kids)
    return [kids]


def _set_struct_items(writer: Any, ref: Any, items: list) -> None:
    from pypdf.generic import ArrayObject, NameObject

    element = _resolve(writer, ref)
    element[NameObject("/K")] = items[0] if len(items) == 1 else ArrayObject(items)


def _struct_kind(writer: Any, ref: Any) -> str | None:
    kind = _resolve(writer, ref).get("/S")
    return str(kind) if kind is not None else None


def _is_content_item(item: Any) -> bool:
    from pypdf.generic import DictionaryObject

    if isinstance(item, bool):
        return False
    if isinstance(item, int):
        return True
    return isinstance(item, DictionaryObject) and ("/MCID" in item or item.get("/Type") == "/MCR")


def _new_struct(writer: Any, kind: str, parent: Any, kid: Any) -> Any:
    from pypdf.generic import DictionaryObject, NameObject

    element = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/StructElem"),
            NameObject("/S"): NameObject(kind),
            NameObject("/P"): parent,
            NameObject("/K"): kid,
        }
    )
    return writer._add_object(element)


def _flatten_non_struct(writer: Any, ref: Any, seen: set, depth: int) -> None:
    """Replace NonStruct elements by their children (PDF/UA-2 forbids them)."""
    from pypdf.generic import IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    flattened = []
    for item in _struct_items(writer, ref):
        if isinstance(item, IndirectObject) and _struct_kind(writer, item) == "/NonStruct":
            _flatten_non_struct(writer, item, seen, depth + 1)
            flattened.extend(_struct_items(writer, item))
        else:
            if isinstance(item, IndirectObject):
                _flatten_non_struct(writer, item, seen, depth + 1)
            flattened.append(item)
    _set_struct_items(writer, ref, flattened)


def _repair_content_items(writer: Any, ref: Any, seen: set, depth: int) -> None:
    """Wrap content items that sit directly under a structure element."""
    from pypdf.generic import IndirectObject, NameObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    kind = _struct_kind(writer, ref)
    repaired = []
    for item in _struct_items(writer, ref):
        if _is_content_item(item):
            if kind == "/Document":
                wrapper = _new_struct(writer, "/P", ref, item)
            elif kind == "/Table":
                cell = _new_struct(writer, "/TD", ref, item)
                row = _new_struct(writer, "/TR", ref, cell)
                _resolve(writer, cell)[NameObject("/P")] = row
                wrapper = row
            elif kind == "/TR":
                wrapper = _new_struct(writer, "/TD", ref, item)
            elif kind == "/LI":
                wrapper = _new_struct(writer, "/LBody", ref, item)
            else:
                wrapper = _new_struct(writer, "/Span", ref, item)
            repaired.append(wrapper)
        else:
            if isinstance(item, IndirectObject):
                _repair_content_items(writer, item, seen, depth + 1)
            repaired.append(item)
    _set_struct_items(writer, ref, repaired)


def _collect_table_rows(writer: Any, ref: Any, rows: list, depth: int) -> None:
    from pypdf.generic import IndirectObject

    if depth > 4:
        return
    for item in _struct_items(writer, ref):
        if not isinstance(item, IndirectObject):
            continue
        kind = _struct_kind(writer, item)
        if kind == "/TR":
            rows.append(item)
        elif kind in ("/THead", "/TBody", "/TFoot"):
            _collect_table_rows(writer, item, rows, depth + 1)


def _table_cells(writer: Any, row: Any) -> list:
    from pypdf.generic import IndirectObject

    return [
        item for item in _struct_items(writer, row) if isinstance(item, IndirectObject) and _struct_kind(writer, item) in ("/TD", "/TH")
    ]


def _pad_table_rows(writer: Any, ref: Any, seen: set, depth: int) -> None:
    """Give every row the same number of cells (PDF/UA-2 table rule)."""
    from pypdf.generic import ArrayObject, IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    if _struct_kind(writer, ref) == "/Table":
        rows: list = []
        _collect_table_rows(writer, ref, rows, 0)
        widest = max((len(_table_cells(writer, row)) for row in rows), default=0)
        for row in rows:
            cells = _table_cells(writer, row)
            if len(cells) >= widest:
                continue
            items = _struct_items(writer, row)
            for _ in range(len(cells), widest):
                items.append(_new_struct(writer, "/TD", row, ArrayObject([])))
            _set_struct_items(writer, row, items)
    for item in _struct_items(writer, ref):
        if isinstance(item, IndirectObject):
            _pad_table_rows(writer, item, seen, depth + 1)


def _fix_parent_entries(writer: Any, ref: Any, seen: set, depth: int) -> None:
    from pypdf.generic import IndirectObject, NameObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    for item in _struct_items(writer, ref):
        if not isinstance(item, IndirectObject):
            continue
        _resolve(writer, item)[NameObject("/P")] = ref
        _fix_parent_entries(writer, item, seen, depth + 1)


def _ensure_figure_alt(writer: Any, ref: Any, seen: set, depth: int) -> None:
    from pypdf.generic import IndirectObject, NameObject, TextStringObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    children = [item for item in _struct_items(writer, ref) if isinstance(item, IndirectObject)]
    for child in children:
        _ensure_figure_alt(writer, child, seen, depth + 1)
    if _struct_kind(writer, ref) != "/Figure":
        return
    element = _resolve(writer, ref)
    if element.get("/Alt") is not None or element.get("/ActualText") is not None:
        return
    inherited = None
    for child in children:
        alt = _resolve(writer, child).get("/Alt")
        if alt is not None:
            inherited = str(alt)
            break
    element[NameObject("/Alt")] = TextStringObject(inherited or "Figure")


def _object_number(obj: Any) -> float | None:
    if isinstance(obj, bool):
        return None
    if isinstance(obj, (int, float)):
        return float(obj)
    return None


def _lookup_name_tree(writer: Any, node: Any, name: str, depth: int) -> Any:
    from pypdf.generic import ArrayObject, DictionaryObject

    if depth > _MAX_STRUCTURE_DEPTH or not isinstance(node, DictionaryObject):
        return None
    names = node.get("/Names")
    if isinstance(names, ArrayObject):
        for index in range(0, len(names) - 1, 2):
            if str(names[index]).lstrip("/") == name.lstrip("/"):
                return names[index + 1]
    kids = node.get("/Kids")
    if isinstance(kids, ArrayObject):
        for kid in kids:
            found = _lookup_name_tree(writer, _resolve(writer, kid), name, depth + 1)
            if found is not None:
                return found
    return None


def _named_destination(writer: Any, name: str) -> Any:
    from pypdf.generic import DictionaryObject

    catalog = writer.root_object
    dests = catalog.get("/Dests")
    if dests is not None:
        dests = _resolve(writer, dests)
        if isinstance(dests, DictionaryObject):
            for key in (name, f"/{name}"):
                if key in dests:
                    return _destination_array(writer, dests[key])
    names = catalog.get("/Names")
    if names is None:
        return None
    names = _resolve(writer, names)
    tree = names.get("/Dests") if isinstance(names, DictionaryObject) else None
    if tree is None:
        return None
    found = _lookup_name_tree(writer, _resolve(writer, tree), name, 0)
    return _destination_array(writer, found) if found is not None else None


def _destination_array(writer: Any, destination: Any) -> list | None:
    from pypdf.generic import ArrayObject, DictionaryObject

    if isinstance(destination, str):
        return _named_destination(writer, str(destination))
    destination = _resolve(writer, destination)
    if isinstance(destination, ArrayObject):
        return list(destination)
    if isinstance(destination, DictionaryObject):
        inner = destination.get("/D")
        return _destination_array(writer, inner) if inner is not None else None
    return None


def _destination_y(array: list) -> float | None:
    if len(array) < 2:
        return None
    kind = str(array[1])
    if kind == "/XYZ" and len(array) > 3:
        return _object_number(array[3])
    if kind in ("/FitH", "/FitBH") and len(array) > 2:
        return _object_number(array[2])
    return None


def _structure_destination(
    writer: Any, destination: Any, page_first: dict, mcid_elements: dict, mcid_positions: dict, fallback: Any
) -> Any:
    from pypdf.generic import ArrayObject, IndirectObject

    array = _destination_array(writer, destination)
    if not array or not isinstance(array[0], IndirectObject):
        return None
    page = array[0].idnum
    element = None
    y = _destination_y(array)
    if y is not None:
        candidates = [(mcid, position) for (candidate_page, mcid), position in mcid_positions.items() if candidate_page == page]
        if candidates:
            mcid, _position = min(candidates, key=lambda candidate: abs(candidate[1] - y))
            element = mcid_elements.get((page, mcid))
    if element is None:
        element = page_first.get(page)
    if element is None:
        element = fallback
    return ArrayObject([element, *array[1:]])


def _collect_destination_map(writer: Any, ref: Any, page_first: dict, mcid_elements: dict, page: Any, seen: set, depth: int) -> None:
    from pypdf.generic import IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    element = _resolve(writer, ref)
    own_page = element.get("/Pg")
    if isinstance(own_page, IndirectObject):
        page = own_page
    if page is not None:
        page_first.setdefault(page.idnum, ref)
    for item in _struct_items(writer, ref):
        if isinstance(item, IndirectObject):
            _collect_destination_map(writer, item, page_first, mcid_elements, page, seen, depth + 1)
        elif _is_content_item(item) and page is not None:
            mcid = None
            if isinstance(item, int) and not isinstance(item, bool):
                mcid = int(item)
            elif item.get("/MCID") is not None:
                mcid = int(item["/MCID"])
            if mcid is not None:
                mcid_elements[(page.idnum, mcid)] = ref


def _page_text_positions(writer: Any, page: Any) -> dict:
    from pypdf.generic import ContentStream, DictionaryObject

    contents = page.get_contents()
    if contents is None:
        return {}
    try:
        stream = ContentStream(contents, writer)
    except Exception:  # malformed content stream: no positions to offer
        return {}
    positions: dict = {}
    stack: list = []
    text_y = 0.0
    for operands, operator in stream.operations:
        if operator == b"BDC":
            mcid = None
            if operands and isinstance(operands[-1], DictionaryObject):
                value = operands[-1].get("/MCID")
                if value is not None:
                    mcid = int(value)
            stack.append(mcid)
        elif operator == b"BMC":
            stack.append(None)
        elif operator == b"EMC":
            if stack:
                stack.pop()
        elif operator == b"Tm" and len(operands) >= 6:
            y = _object_number(operands[5])
            if y is not None:
                text_y = y
        elif operator in (b"Td", b"TD") and len(operands) >= 2:
            y = _object_number(operands[1])
            if y is not None:
                text_y += y
        elif operator in (b"Tj", b"TJ", b"'", b'"') and stack and stack[-1] is not None:
            mcid = stack[-1]
            positions[mcid] = min(positions.get(mcid, text_y), text_y)
    return positions


def _collect_outline_items(writer: Any, node: Any, items: list, seen: set, depth: int) -> None:
    from pypdf.generic import IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, node):
        return
    first = _resolve(writer, node).get("/First")
    current = first if isinstance(first, IndirectObject) else None
    while current is not None:
        items.append(current)
        _collect_outline_items(writer, current, items, seen, depth + 1)
        next_item = _resolve(writer, current).get("/Next")
        current = next_item if isinstance(next_item, IndirectObject) else None
        if current is not None and (current.idnum, current.generation) in seen:
            break


def _apply_structure_destinations(writer: Any) -> None:
    """Point outline and link destinations at structure elements (PDF/UA-2)."""
    from pypdf.generic import DictionaryObject, IndirectObject, NameObject

    root = writer.root_object
    struct_root = root.get("/StructTreeRoot")
    if struct_root is None:
        return
    document_element = next(
        (item for item in _struct_items(writer, struct_root) if isinstance(item, IndirectObject)),
        None,
    )
    if document_element is None:
        return
    page_first: dict = {}
    mcid_elements: dict = {}
    _collect_destination_map(writer, document_element, page_first, mcid_elements, None, set(), 0)
    mcid_positions: dict = {}
    for page in writer.pages:
        page_ref = page.indirect_reference
        if page_ref is None:
            continue
        for mcid, position in _page_text_positions(writer, page).items():
            mcid_positions[(page_ref.idnum, mcid)] = position

    def convert(destination: Any) -> Any:
        return _structure_destination(writer, destination, page_first, mcid_elements, mcid_positions, document_element)

    outline_items: list = []
    outlines = root.get("/Outlines")
    if isinstance(outlines, IndirectObject):
        _collect_outline_items(writer, outlines, outline_items, set(), 0)
    for item in outline_items:
        element = _resolve(writer, item)
        destination = element.get("/Dest")
        if destination is not None:
            converted = convert(destination)
            if converted is not None:
                element[NameObject("/Dest")] = converted
        action = element.get("/A")
        action_dict = _resolve(writer, action) if action is not None else None
        if isinstance(action_dict, DictionaryObject) and action_dict.get("/S") == "/GoTo":
            target = action_dict.get("/D")
            if target is not None:
                converted = convert(target)
                if converted is not None:
                    action_dict[NameObject("/D")] = converted

    for page in writer.pages:
        annots = page.get("/Annots")
        if annots is None:
            continue
        for annot in _resolve(writer, annots):
            if not isinstance(annot, IndirectObject):
                continue
            annotation = _resolve(writer, annot)
            if annotation.get("/Subtype") != "/Link":
                continue
            destination = annotation.get("/Dest")
            converted = convert(destination) if destination is not None else None
            action = annotation.get("/A")
            action_dict = _resolve(writer, action) if action is not None else None
            action_converted = None
            if isinstance(action_dict, DictionaryObject) and action_dict.get("/S") == "/GoTo":
                target = action_dict.get("/D")
                if target is not None:
                    action_converted = convert(target)
            if converted is not None:
                annotation[NameObject("/Dest")] = converted
            if action_converted is not None and isinstance(action_dict, DictionaryObject):
                action_dict[NameObject("/D")] = action_converted


def _prepare_pdf_ua2(writer: Any) -> None:
    """Apply the PDF/UA-2 structure repairs on top of Chromium's tagging."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject, TextStringObject

    root = writer.root_object
    struct_root = root.get("/StructTreeRoot")
    if struct_root is None:
        raise ValueError("PDF/UA-2 requires a tagged PDF with a structure tree")
    struct_root_dict = _resolve(writer, struct_root)
    document_element = next(
        (item for item in _struct_items(writer, struct_root_dict) if isinstance(item, IndirectObject)),
        None,
    )
    if document_element is None:
        raise ValueError("PDF/UA-2 requires a Document structure element")
    namespace = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Namespace"),
            NameObject("/NS"): TextStringObject(_UA2_NAMESPACE),
        }
    )
    namespace_ref = writer._add_object(namespace)
    _resolve(writer, document_element)[NameObject("/NS")] = namespace_ref
    struct_root_dict[NameObject("/Namespaces")] = ArrayObject([namespace_ref])
    _flatten_non_struct(writer, document_element, set(), 0)
    _repair_content_items(writer, document_element, set(), 0)
    _pad_table_rows(writer, document_element, set(), 0)
    _fix_parent_entries(writer, document_element, set(), 0)
    _ensure_figure_alt(writer, document_element, set(), 0)
    _apply_structure_destinations(writer)


def apply_pdf_metadata(
    pdf_bytes: bytes,
    metadata: dict[str, Any] | None = None,
    pdf_ua: bool = False,
    pdf_a: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    encryption: dict[str, Any] | None = None,
    pdf_ua2: bool = False,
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
    embedded files; PDF/A-1 and PDF/A-2 reject them, PDF/A-3 and PDF/A-4
    accept them, PDF/A-4f requires one. ``encryption`` accepts
    ``user_password``, ``owner_password`` and a ``permissions`` mapping; it
    uses AES-256 and cannot be combined with PDF/A or PDF/UA. PDF/A-4 cannot
    be combined with PDF/UA-1, PDF/A-1 cannot be combined with PDF/UA-1, and
    PDF/UA-2 requires PDF 2.0 (PDF/A-4 or no PDF/A profile).
    """
    if not isinstance(pdf_ua, bool) or not isinstance(pdf_ua2, bool):
        raise ValueError("PDF/UA flags must be booleans")
    if pdf_ua and pdf_ua2:
        raise ValueError("PDF/UA-1 and PDF/UA-2 cannot be combined")
    if pdf_a is not None and pdf_a not in _PDF_A_VALUES:
        raise ValueError("Unsupported PDF/A conformance (expected " + ", ".join(f"'{value}'" for value in sorted(_PDF_A_VALUES)) + ")")
    part = _PDF_A_PROFILES[pdf_a][0] if pdf_a else None
    if pdf_a in _PDF_A4_VALUES and pdf_ua:
        raise ValueError(f"PDF/A-{pdf_a.upper()} cannot be combined with PDF/UA-1; use PDF/UA-2")
    if part == "1" and pdf_ua:
        raise ValueError("PDF/A-1 (PDF 1.4) cannot be combined with PDF/UA-1")
    if part is not None and part != "4" and pdf_ua2:
        raise ValueError("PDF/UA-2 requires PDF 2.0; combine it with PDF/A-4 or no PDF/A profile")
    values = _normalize_metadata(metadata)
    attachment_specs = _normalize_attachments(attachments)
    encryption_spec = _normalize_encryption(encryption)
    if part in ("1", "2") and attachment_specs:
        raise ValueError(f"PDF/A-{pdf_a} does not allow embedded files; use PDF/A-3")
    if pdf_a == "4" and attachment_specs:
        raise ValueError("PDF/A-4 only allows PDF/A-compliant embedded files; use PDF/A-4e or PDF/A-4f")
    if pdf_a == "4f" and not attachment_specs:
        raise ValueError("PDF/A-4f requires at least one embedded file")
    if encryption_spec and (pdf_a or pdf_ua or pdf_ua2):
        raise ValueError("PDF encryption cannot be combined with PDF/A or PDF/UA")
    if not values and not pdf_ua and not pdf_ua2 and not pdf_a and not attachment_specs and not encryption_spec:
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
    if pdf_ua or pdf_ua2 or pdf_a:
        ua_metadata = dict(values)
        ua_metadata.setdefault("title", str(reader.metadata.title) if reader.metadata and reader.metadata.title else "Report")
        writer.xmp_metadata = _xmp(ua_metadata, pdf_ua, pdf_a, pdf_ua2)
        metadata_stream = root["/Metadata"].get_object()
        metadata_stream[NameObject("/Type")] = NameObject("/Metadata")
        metadata_stream[NameObject("/Subtype")] = NameObject("/XML")
    if pdf_ua2:
        _prepare_pdf_ua2(writer)
    if part == "1":
        _add_cid_sets(writer)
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


@dataclass(frozen=True)
class PdfAttachmentInfo:
    """Metadata for one embedded file, without its bytes."""

    name: str
    mime_type: str
    size: int
    description: str | None = None
    relationship: str | None = None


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

"""PDF/A output intents, CIDSet streams and PDF/UA-2 structure repairs."""

from __future__ import annotations

from typing import Any

from isis_report_lib.errors import PdfError
from isis_report_lib.pdf_processing.artifacts import repair_untagged_content
from isis_report_lib.pdf_processing.common import _MAX_STRUCTURE_DEPTH, _add_object, _mark, _resolve

_UA2_NAMESPACE = "http://iso.org/pdf2/ssn"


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


def _collect_type0_fonts(writer: Any, resources: Any, fonts: dict[int, Any], depth: int = 0) -> None:
    """Type0 fonts reachable from a resources dictionary (form XObjects included)."""
    from pypdf.generic import DictionaryObject, IndirectObject

    if depth > 8:
        return
    resources = _resolve(writer, resources) if resources is not None else None
    if not isinstance(resources, DictionaryObject):
        return
    entries = resources.get("/Font")
    entries = _resolve(writer, entries) if entries is not None else None
    if isinstance(entries, DictionaryObject):
        for ref in entries.values():
            if not isinstance(ref, IndirectObject):
                continue
            font = _resolve(writer, ref)
            if isinstance(font, DictionaryObject) and font.get("/Subtype") == "/Type0":
                fonts[ref.idnum] = font
    xobjects = resources.get("/XObject")
    xobjects = _resolve(writer, xobjects) if xobjects is not None else None
    if isinstance(xobjects, DictionaryObject):
        for ref in xobjects.values():
            xobject = _resolve(writer, ref) if isinstance(ref, IndirectObject) else ref
            if isinstance(xobject, DictionaryObject) and xobject.get("/Subtype") == "/Form":
                _collect_type0_fonts(writer, xobject.get("/Resources") or resources, fonts, depth + 1)


def _add_cid_sets(writer: Any) -> None:
    """Attach a CIDSet stream to every Type0 font descriptor (PDF/A-1b)."""
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, IndirectObject, NameObject

    used: dict[int, set[int]] = {}
    fonts: dict[int, Any] = {}
    for page in writer.pages:
        _scan_stream_cids(writer, page.get_contents(), page.get("/Resources"), used, 0)
        _collect_type0_fonts(writer, page.get("/Resources"), fonts)

    pending: dict[int, set[int]] = {}
    descriptors: dict[int, Any] = {}
    for index, obj in fonts.items():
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
        descriptor[NameObject("/CIDSet")] = _add_object(writer, stream)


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
    return _add_object(writer, element)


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
                if kind == "/LI" and _struct_kind(writer, item) == "/Link":
                    # PDF/UA-2: <LI> shall not contain <Link> directly.
                    wrapper = _new_struct(writer, "/LBody", ref, item)
                    repaired.append(wrapper)
                    continue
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


def _cell_span(writer: Any, cell: Any) -> int:
    """Effective column span of a table cell (its /ColSpan attribute, default 1)."""
    from pypdf.generic import ArrayObject, DictionaryObject

    attributes = _resolve(writer, cell).get("/A")
    entries = []
    if isinstance(attributes, ArrayObject):
        entries = [_resolve(writer, entry) for entry in attributes]
    elif attributes is not None:
        entries = [_resolve(writer, attributes)]
    span = 1
    for entry in entries:
        if isinstance(entry, DictionaryObject) and entry.get("/ColSpan") is not None:
            try:
                span = int(entry["/ColSpan"])  # type: ignore[call-overload]
            except (TypeError, ValueError):
                pass
    return max(span, 1)


def _pad_table_rows(writer: Any, ref: Any, seen: set, depth: int) -> None:
    """Give every row the same number of columns (PDF/UA-2 table rule)."""
    from pypdf.generic import ArrayObject, IndirectObject

    if depth > _MAX_STRUCTURE_DEPTH or not _mark(seen, ref):
        return
    if _struct_kind(writer, ref) == "/Table":
        rows: list = []
        _collect_table_rows(writer, ref, rows, 0)
        widest = max(
            (sum(_cell_span(writer, cell) for cell in _table_cells(writer, row)) for row in rows),
            default=0,
        )
        for row in rows:
            cells = _table_cells(writer, row)
            current = sum(_cell_span(writer, cell) for cell in cells)
            if current >= widest:
                continue
            items = _struct_items(writer, row)
            for _ in range(current, widest):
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


def _check_pdfa1_restrictions(writer: Any) -> None:
    """Reject content that PDF/A-1 forbids (transparency, JPEG 2000).

    PDF/A-1 is based on PDF 1.4, which has no transparency and no JPEG 2000
    images. Failing closed with an actionable message is better than writing a
    file that a validator rejects.
    """
    from pypdf.generic import ArrayObject, DictionaryObject

    from isis_report_lib.errors import PdfError

    def reject(detail: str) -> None:
        raise PdfError(f"PDF/A-1 does not allow {detail}; use PDF/A-2b or PDF/A-3b instead", field="pdf_a")

    for page in writer.pages:
        group = page.get("/Group")
        if group is not None and _resolve(writer, group).get("/S") == "/Transparency":
            reject("transparency groups")
        resources = page.get("/Resources")
        resources = _resolve(writer, resources) if resources is not None else None
        if not isinstance(resources, DictionaryObject):
            continue
        states = resources.get("/ExtGState")
        states = _resolve(writer, states) if states is not None else None
        if isinstance(states, DictionaryObject):
            for name, entry in states.items():
                state = _resolve(writer, entry)
                if not isinstance(state, DictionaryObject):
                    continue
                for key in ("/CA", "/ca"):
                    alpha = state.get(key)
                    if alpha is not None:
                        try:
                            transparent = float(alpha) < 1.0
                        except (TypeError, ValueError):
                            transparent = False
                        if transparent:
                            reject(f"transparency (ExtGState {name} sets {key} {alpha})")
                blend = state.get("/BM")
                if blend is not None and str(blend) not in ("/Normal", "/Compatible"):
                    reject(f"blend modes (ExtGState {name} uses {blend})")
                if state.get("/SMask") is not None:
                    reject(f"soft masks (ExtGState {name})")
        xobjects = resources.get("/XObject")
        xobjects = _resolve(writer, xobjects) if xobjects is not None else None
        if isinstance(xobjects, DictionaryObject):
            for name, entry in xobjects.items():
                stream = _resolve(writer, entry)
                if not isinstance(stream, DictionaryObject):
                    continue
                filters = stream.get("/Filter")
                if isinstance(filters, ArrayObject):
                    filter_names = [str(item) for item in filters]
                elif filters is not None:
                    filter_names = [str(filters)]
                else:
                    filter_names = []
                if "/JPXDecode" in filter_names:
                    reject(f"JPEG 2000 images (XObject {name})")
                if stream.get("/SMask") is not None:
                    reject(f"soft-masked images (XObject {name})")


def _prepare_pdf_ua2(writer: Any) -> None:
    """Apply the PDF/UA-2 structure repairs on top of Chromium's tagging."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject, TextStringObject

    root = writer.root_object
    struct_root = root.get("/StructTreeRoot")
    if struct_root is None:
        raise PdfError("PDF/UA-2 requires a tagged PDF with a structure tree", field="pdf_ua2")
    struct_root_dict = _resolve(writer, struct_root)
    document_element = next(
        (item for item in _struct_items(writer, struct_root_dict) if isinstance(item, IndirectObject)),
        None,
    )
    if document_element is None:
        raise PdfError("PDF/UA-2 requires a Document structure element", field="pdf_ua2")
    namespace = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Namespace"),
            NameObject("/NS"): TextStringObject(_UA2_NAMESPACE),
        }
    )
    namespace_ref = _add_object(writer, namespace)
    _resolve(writer, document_element)[NameObject("/NS")] = namespace_ref
    struct_root_dict[NameObject("/Namespaces")] = ArrayObject([namespace_ref])
    _flatten_non_struct(writer, document_element, set(), 0)
    _repair_content_items(writer, document_element, set(), 0)
    _pad_table_rows(writer, document_element, set(), 0)
    _fix_parent_entries(writer, document_element, set(), 0)
    _ensure_figure_alt(writer, document_element, set(), 0)
    _apply_structure_destinations(writer)
    repair_untagged_content(writer)

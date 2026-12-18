"""Mark untagged page content as artifacts (PDF/UA-2 8.2.2).

Chromium tags text but leaves some decorative drawing (borders, backgrounds)
outside any marked-content sequence. PDF/UA-2 requires every piece of content to
be either tagged as real content or marked as an artifact, so this pass wraps
unmarked top-level runs in ``/Artifact`` - but only when the run contains no
text-showing operator, so real text is never hidden from assistive technology.
"""

from __future__ import annotations

from typing import Any

_WHITESPACE = b"\x00\t\n\x0c\r "
_WORDS = (b"BMC", b"BDC", b"EMC", b"BI", b"Tj", b"TJ")


def _inline_image_end(data: bytes, index: int) -> int:
    """End offset of an inline image whose dictionary starts at ``index``."""
    id_index = data.find(b"ID", index)
    if id_index < 0:
        return len(data)
    position = id_index + 3  # "ID" plus one whitespace byte
    while True:
        found = data.find(b"EI", position)
        if found < 0:
            return len(data)
        before = data[found - 1 : found]
        after = data[found + 2 : found + 3]
        if (not before or before in _WHITESPACE) and (not after or after in _WHITESPACE):
            return found + 2
        position = found + 2


def _dictionary_end(data: bytes, index: int) -> int:
    """End offset of a PDF dictionary starting at ``index`` (handles nesting)."""
    depth = 0
    length = len(data)
    while index < length:
        if data[index : index + 2] == b"<<":
            depth += 1
            index += 2
        elif data[index : index + 2] == b">>":
            depth -= 1
            index += 2
            if depth == 0:
                return index
        elif data[index] == 0x28:  # literal string inside the dictionary
            string_depth, index = 1, index + 1
            while index < length and string_depth:
                if data[index] == 0x5C:
                    index += 2
                elif data[index] == 0x28:
                    string_depth, index = string_depth + 1, index + 1
                elif data[index] == 0x29:
                    string_depth, index = string_depth - 1, index + 1
                else:
                    index += 1
        else:
            index += 1
    return length


def _tokens(data: bytes):
    """Yield (kind, start, end) for every operator word and inline image.

    ``kind`` is the operator word as text (``BMC``, ``Tj``, ``S``, ...) or
    ``BI`` for an inline image span.
    """
    index, length = 0, len(data)
    while index < length:
        char = data[index]
        if char == 0x25:  # comment
            end = data.find(b"\n", index)
            index = length if end < 0 else end + 1
        elif char == 0x28:  # literal string
            depth, index = 1, index + 1
            while index < length and depth:
                if data[index] == 0x5C:
                    index += 2
                elif data[index] == 0x28:
                    depth, index = depth + 1, index + 1
                elif data[index] == 0x29:
                    depth, index = depth - 1, index + 1
                else:
                    index += 1
        elif char == 0x2F:  # name object
            index += 1
            while index < length and data[index] not in b"\x00\t\n\x0c\r ()<>[]{}/%":
                index += 1
        elif char == 0x3C:  # hex string or dictionary
            if data[index : index + 2] == b"<<":
                index = _dictionary_end(data, index)
            else:
                end = data.find(b">", index)
                index = length if end < 0 else end + 1
        elif 0x41 <= char <= 0x5A or 0x61 <= char <= 0x7A:
            start = index
            while index < length and (0x41 <= data[index] <= 0x5A or 0x61 <= data[index] <= 0x7A):
                index += 1
            word = data[start:index]
            if word == b"BI":
                end = _inline_image_end(data, index)
                yield "BI", start, end
                index = end
            else:
                yield word.decode("latin-1"), start, index
        else:
            index += 1


def _wrappable(tokens: list[tuple[str, int, int]], start: int, end: int) -> bool:
    """True when the run has at least one operator and no text-showing one."""
    words = [kind for kind, position, _token_end in tokens if start <= position < end]
    if not words:
        return False
    return not any(word in ("Tj", "TJ") for word in words)


def mark_artifacts(data: bytes) -> bytes:
    """Wrap unmarked top-level runs in ``/Artifact`` marked content."""
    tokens = list(_tokens(data))
    if not any(kind in ("BMC", "BDC") for kind, _start, _end in tokens):
        return data  # nothing is tagged: leave the stream untouched
    inserts: list[tuple[int, bytes]] = []
    depth = 0
    run_start = 0
    last_end = 0
    for kind, _start, end in tokens:
        if kind == "BI":
            last_end = end
            continue
        if kind in ("BMC", "BDC"):
            if depth == 0 and _wrappable(tokens, run_start, last_end):
                inserts.append((run_start, b"\n/Artifact BMC\n"))
                inserts.append((last_end, b"\nEMC\n"))
            depth += 1
        elif kind == "EMC":
            depth = max(0, depth - 1)
            if depth == 0:
                run_start = end
        last_end = end
    if depth == 0 and _wrappable(tokens, run_start, len(data)):
        inserts.append((run_start, b"\n/Artifact BMC\n"))
        inserts.append((len(data), b"\nEMC\n"))
    if not inserts:
        return data
    out = bytearray()
    position = 0
    for offset, chunk in sorted(inserts, key=lambda item: item[0]):
        out += data[position:offset]
        out += chunk
        position = offset
    out += data[position:]
    return bytes(out)


def repair_untagged_content(writer: Any) -> None:
    """Wrap page content that is neither tagged nor an artifact (PDF/UA-2 8.2.2)."""
    from pypdf.generic import ArrayObject, DecodedStreamObject, NameObject

    from isis_report_lib.pdf_processing.common import _add_object, _resolve

    for page in writer.pages:
        contents = page.get("/Contents")
        if contents is None:
            continue
        items = contents if isinstance(contents, ArrayObject) else [contents]
        data = b"\n".join(_resolve(writer, item).get_data() for item in items)
        marked = mark_artifacts(data)
        if marked == data:
            continue
        stream = DecodedStreamObject()
        stream.set_data(marked)
        page[NameObject("/Contents")] = _add_object(writer, stream)
